"""Single-worker campaign, append-only reservations, live gates and offline rehearsal."""
import contextlib
import datetime as dt
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid

import plan
import policy

UTC = dt.timezone.utc
ZERO = '0' * 64
RESERVE_SECONDS = 200
MODEL = 'claude-opus-5-5'
HARD = {'AUTH_REQUIRED', 'MODEL_UNAVAILABLE', 'MODEL_IDENTITY_MISMATCH', 'MODEL_PIN_REQUIRED',
        'USAGE_LIMIT', 'CLI_ARGUMENT_REJECTED', 'CLAUDE_NOT_FOUND', 'PERMISSION_DENIAL_REPORTED',
        'MULTI_TURN_OR_UNREPORTED', 'PACKET_TOO_LARGE', 'invalid_adapter_envelope',
        'ADAPTER_INTERNAL_ERROR', 'RESPONSE_TOO_LARGE', 'adapter_exit_or_response_limit',
        'INVALID_CLI_ENVELOPE', 'CLI_NON_JSON_RESPONSE', 'CLI_NON_JSON_ERROR'}
TRANSIENT = {'CLI_PROVIDER_ERROR', 'CLI_TIMEOUT', 'model_timeout'}
NORMAL_INVALID = {'DECISION_INVALID_JSON', 'DECISION_NOT_TEXT'}

class Stop(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise Stop(message)

def utc():
    return dt.datetime.now(UTC)

def canon(x):
    return json.dumps(x, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def stamp():
    return utc().strftime('%Y%m%dT%H%M%S%fZ')

def js(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4_000_000:
        raise Stop('Missing or invalid local record: ' + path.name)
    return json.loads(path.read_bytes())

def syncdir(path):
    fd = os.open(str(path), os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def write_once(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.parent / ('.pending-' + uuid.uuid4().hex)
    try:
        with tmp.open('xb') as f:
            f.write(canon(value) + b'\n')
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)
        syncdir(path.parent)
    finally:
        if tmp.exists():
            tmp.unlink()

def digest_protocol(root):
    return (root/'protocol.sha256').read_text().strip().split()[0]

@contextlib.contextmanager
def locked(root):
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    file = root / '.campaign.lock'
    require(not file.is_symlink(), 'Invalid campaign lock.')
    with file.open('a+') as fp:
        try:
            fcntl.flock(fp, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop('Another process owns this campaign. Use status or wait for it to finish.')
        fp.seek(0)
        fp.truncate()
        fp.write('%s %s\n' % (os.getpid(), utc().isoformat()))
        fp.flush()
        try:
            yield
        finally:
            fcntl.flock(fp, fcntl.LOCK_UN)

def busy(root):
    p = root/'.campaign.lock'
    if not p.exists():
        return False
    with p.open('r') as fp:
        try:
            fcntl.flock(fp, fcntl.LOCK_SH | fcntl.LOCK_NB)
            fcntl.flock(fp, fcntl.LOCK_UN)
            return False
        except BlockingIOError:
            return True

def read_ledger(root):
    path = root/'ledger.jsonl'
    if not path.exists():
        return []
    require(not path.is_symlink() and path.stat().st_size < 8_000_000, 'Unsafe ledger.')
    raw = path.read_bytes()
    require(not raw or raw.endswith(b'\n'), 'Incomplete ledger record. Preserve the original.')
    events, pending, next_id = [], {}, 1
    protocol_hash = digest_protocol(root)
    au=root/'authorization.json'
    auth_hash=sha(au.read_bytes()) if au.is_file() else None
    for line in raw.splitlines():
        row = json.loads(line)
        body = dict(row)
        digest = body.pop('hash')
        require(sha(canon(body)) == digest and body['prev'] == (events[-1]['hash'] if events else ZERO)
                and body['protocol_sha256'] == protocol_hash and body.get('authorization_sha256')==auth_hash, 'Ledger integrity check failed.')
        kind, call_id = row['event'], row['id']
        require(type(call_id) is int and re.fullmatch('[0-9a-f]{64}', row['packet_sha256']), 'Invalid reservation.')
        if kind == 'reserve':
            require(call_id == next_id, 'Duplicate or nonsequential reservation.')
            pending[call_id] = row
            next_id += 1
        else:
            require(kind == 'complete' and call_id in pending, 'Completion without matching reservation.')
            first = pending.pop(call_id)
            require(row['slot_id'] == first['slot_id'] and row['packet_sha256'] == first['packet_sha256'],
                    'Receipt and reservation mismatch.')
            policy.safe_receipt(row['receipt'])
        events.append(row)
    return events

def append(root, events, kind, call_id, slot_id, packet_hash, **extra):
    row = dict(event=kind, id=call_id, slot_id=slot_id, packet_sha256=packet_hash,
               protocol_sha256=digest_protocol(root), utc=utc().isoformat(),
               prev=events[-1]['hash'] if events else ZERO,
               authorization_sha256=sha((root/'authorization.json').read_bytes()) if (root/'authorization.json').is_file() else None, **extra)
    row['hash'] = sha(canon(row))
    with (root/'ledger.jsonl').open('ab') as fp:
        fp.write(canon(row) + b'\n')
        fp.flush()
        os.fsync(fp.fileno())
    if not events:
        syncdir(root)
    events.append(row)
    return row

def resources(events):
    reserved = [e for e in events if e['event'] == 'reserve']
    completed = [e for e in events if e['event'] == 'complete']
    costs = [e['receipt'].get('usage', {}).get('cost_usd') for e in completed]
    known = [c for c in costs if c is not None]
    return {'attempts': len(reserved), 'complete_receipts': len(completed),
            'unknown_cost': len(reserved) - len(known), 'reported_usd': math.fsum(known),
            'cost_records': len(known), 'uncertain': len(reserved) - len(completed)}

def limits(protocol, cap, hours, usd):
    require(type(cap) is int and 2 <= cap <= protocol['max_calls'], 'Call cap outside the frozen profile.')
    require(0 < hours <= 6 and math.isfinite(hours), 'Wall limit must be above zero and at most six hours.')
    require(usd is None or (math.isfinite(usd) and 0 < usd), 'Optional reported cost guard must be positive and finite.')

def auth(root, protocol, cap, hours, usd, scope):
    limits(protocol, cap, hours, usd)
    path = root/'authorization.json'
    if path.exists():
        previous = js(path)
        start = dt.datetime.fromisoformat(previous['started_utc'])
        require(dt.datetime.fromisoformat(previous['deadline_utc']) == start + dt.timedelta(hours=previous['max_hours'])
                and start.tzinfo is not None and previous['mode']==protocol['mode'], 'Frozen campaign clock or mode changed.')
        read_ledger(root)
        require(previous['protocol_sha256'] == digest_protocol(root) and
                previous['max_hours'] == hours and previous['max_reported_usd'] == usd,
                'Frozen authorization differs. Use the original time and cost limits.')
        if scope == 'run':
            require(cap <= previous['max_total_model_calls'], 'Call limit exceeds the original ceiling.')
        return previous
    start = utc()
    data = dict(protocol_sha256=digest_protocol(root), max_total_model_calls=cap,
                max_hours=hours, max_reported_usd=usd, started_utc=start.isoformat(),
                deadline_utc=(start + dt.timedelta(hours=hours)).isoformat(), scope=scope,
                qualification_max_calls=2, research_requires_explicit_run=True, mode=protocol['mode'])
    write_once(path, data)
    return data

def current_environment(kit, mode):
    ps = policy.probe_packets()
    facts = {'model':MODEL, 'probe_sha256':sha(canon(ps)), 'mode':mode}
    if mode == 'mock':
        return dict(facts, cli_version='MOCK', binary_sha256=ZERO)
    exe = shutil.which('claude')
    require(exe is not None, 'Claude CLI unavailable. Restore the PATH used by Lab 4.')
    binary = Path(exe).resolve(strict=True)
    result = subprocess.run([str(binary), '--version'], capture_output=True, text=True, timeout=15, check=True)
    version = result.stdout.strip()
    require(bool(re.fullmatch(r'[0-9A-Za-z(). +_-]{1,100}', version)), 'Unrecognized CLI version response.')
    h = hashlib.sha256()
    with binary.open('rb') as fp:
        for chunk in iter(lambda: fp.read(4*1024*1024), b''):
            h.update(chunk)
    return dict(facts, cli_version=version, binary_sha256=h.hexdigest())

def error_code(receipt):
    return receipt.get('adapter_error') or receipt.get('error')

class Worker:
    def __init__(self, root, authorization, cap, transport):
        self.root, self.auth, self.cap, self.transport = root, authorization, cap, transport
        self.events = read_ledger(root)
        self.start_mono = time.monotonic()
        self.start_wall = utc()

    def guard(self, required=1):
        info = resources(self.events)
        require(info['attempts'] + required <= self.cap, 'CALL_LIMIT. Remaining allowance cannot cover the next operation.')
        deadline = dt.datetime.fromisoformat(self.auth['deadline_utc'])
        effective_now = max(utc(), self.start_wall + dt.timedelta(seconds=time.monotonic() - self.start_mono))
        require((deadline-effective_now).total_seconds() >= RESERVE_SECONDS, 'TIME_LIMIT. Too little time remains for a bounded call.')
        recent = [error_code(e['receipt']) for e in self.events if e['event']=='complete']
        if recent:
            code = recent[-1]
            require(not code or code in NORMAL_INVALID | TRANSIENT, 'TRANSPORT_BLOCKED (' + str(code) + ').')
            require(not (len(recent) >= 3 and all(c in TRANSIENT for c in recent[-3:])), 'Three consecutive transport failures.')
        if self.auth['max_reported_usd'] is not None:
            require(not info['unknown_cost'], 'COST_UNKNOWN. A reserved call lacks a reported cost.')
            require(info['reported_usd'] < self.auth['max_reported_usd'], 'COST_LIMIT. Reported cost reached the owner limit.')

    def call(self, slot_id, packet):
        self.guard()
        packed = canon(packet)
        require(len(packed)<=65536, 'Packet exceeds the qualified adapter size.')
        packet_hash = sha(packed)
        call_id = resources(self.events)['attempts'] + 1
        append(self.root, self.events, 'reserve', call_id, slot_id, packet_hash)
        result, receipt = self.transport(packet)
        receipt = policy.safe_receipt(receipt)
        answer_digest = sha(json.dumps(result, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode())
        append(self.root, self.events, 'complete', call_id, slot_id, packet_hash, receipt=receipt, answer_sha256=answer_digest)
        return result, receipt, call_id

def make_worker(root, protocol, auth_record, cap, check_auth=False):
    kit, _ = plan.paths(root)
    if protocol['mode'] == 'mock':
        require(auth_record['mode']=='mock', 'Mock/fresh authorization mismatch.')
        transport = policy.mock_call
    else:
        require(protocol['mode'] == auth_record['mode'] == 'fresh', 'Invalid campaign mode.')
        runner, lock = policy.qualified_transport(kit)
        require(os.access(lock['adapter'], os.X_OK), 'The original adapter needs its owner execute permission. See START_HERE.md.')
        if check_auth:
            policy.check_auth(runner)
        binary = Path(shutil.which('claude')).resolve(strict=True)
        def identity(path):
            st=path.stat()
            return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)
        initial = identity(binary)
        def transport(packet):
            current=Path(shutil.which('claude') or '/nonexistent').resolve(strict=True)
            require(current==binary and identity(current)==initial, 'Guarded Claude binary changed during the campaign.')
            return runner.model_turn(lock, packet)
    return Worker(root,auth_record,cap,transport)

def qualify(root, p, a, cap=2):
    require(cap == 2, 'Qualification requires exactly the two reserved probe positions.')
    folder = root/'qualification'
    folder.mkdir(exist_ok=True, mode=0o700)
    env = current_environment(plan.paths(root)[0], p['mode'])
    env['protocol_sha256'] = digest_protocol(root)
    gate = folder/'PASS.json'
    if gate.exists():
        check_qualification(root, env)
        return
    worker = make_worker(root,p,a,2,True)
    require(not worker.events, 'Qualification already has attempts. Preserve the run and collect it.')
    for i,(packet,expected) in enumerate(policy.probe_packets(), 1):
        name = 'PROBE%d' % i
        value, receipt, rid = worker.call(name, packet)
        passed = not error_code(receipt) and canon(value)==canon(expected)
        write_once(folder/(name+'.json'), dict(protocol_sha256=digest_protocol(root), id=rid, passed=passed,
                   packet_sha256=sha(canon(packet)), receipt=receipt))
        require(passed, name+' failed guarded qualification ('+str(error_code(receipt) or 'unexpected decision')+').')
    write_once(gate, env)
    check_qualification(root,env)
    print('QUALIFICATION PASS | object and integer accepted by the guarded interface',flush=True)

def check_qualification(root, env):
    folder = root/'qualification'
    require(js(folder/'PASS.json') == env, 'Qualification does not match the frozen code, prompts or installed CLI.')
    events = read_ledger(root)
    completions = {e['id']:e for e in events if e['event']=='complete'}
    for i,(packet,expected) in enumerate(policy.probe_packets(),1):
        rec, e = js(folder/('PROBE%d.json' % i)), completions.get(i,{})
        require(rec.get('passed') is True and rec['id']==i and e.get('slot_id')=='PROBE%d'%i
                and rec['protocol_sha256']==digest_protocol(root) and rec['receipt']==e['receipt']
                and not error_code(e['receipt']) and rec['packet_sha256']==e['packet_sha256']==sha(canon(packet))
                and e.get('answer_sha256')==sha(canon(expected)),
                'Qualification receipt unavailable or changed.')

def cohort(c):
    return 'real' if c['id'].startswith('R') else 'synthetic'

def baseline_slot(c):
    return dict(slot_id='F-'+c['id'], arm='F', case_id=c['id'], group=c['group'], cohort=cohort(c),
                repeat=0, block=0, planned_order=0, max_calls=0)

def baseline_dir(root,c):
    return root/'baseline'/cohort(c)/c['id']

def baselines(root, cases):
    dr = plan.dr_for(root)
    for c in cases.values():
        path, slot = baseline_dir(root,c), baseline_slot(c)
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        data=plan.case_data(root,c)
        if not path.exists():
            policy.execute_trial(path,slot,c,data,dr,digest_protocol(root),mode='fixed')
        policy.verify_trial(path,slot,c,data,dr,digest_protocol(root),mode='fixed')

def valid_snapshot(path, p, count, baseline_count):
    import reporting
    result = reporting.check_archive(path)
    require(result['status'] in ('PARTIAL','COMPLETE') and result['mode'] == p['mode']
            and result['verified']==count and result['integrity_failures']==0
            and result['baselines_verified']==baseline_count,
            'Snapshot failed independent replay, baseline or archive checks.')
    return result

def checkpoint_export(root, dest):
    import reporting
    # Temporary gate copies are reopened here; only the final owner-facing copy is announced.
    with contextlib.redirect_stdout(io.StringIO()):
        return reporting.collect(root, downloads=Path(dest), reveal=False)

def baseline_gate(root, p, cases):
    import reporting, csv, zipfile, io
    with tempfile.TemporaryDirectory(prefix='overnight-check-') as d:
        path=checkpoint_export(root,d)
        summary=reporting.check_archive(path)
        require(summary['baselines_verified']==len(cases) and summary['integrity_failures']==0
                and summary['mode']==p['mode'], 'Baseline archive failed independent verification.')
        with zipfile.ZipFile(path) as z:
            rows=list(csv.DictReader(io.StringIO(z.read('FIXED_BASELINES.csv').decode())))
        for row in rows:
            if row['cohort']=='real':
                require(str(row['supported_success']).lower() in ('1','true')
                        and int(row['inspections'])==2, 'Original fixed checklist did not reproduce five successes with ten inspections.')
        require(sum(row['cohort']=='real' for row in rows)==5, 'Real checklist count mismatch.')

def research(root, protocol, rows, cases, authorization, cap, resume=False, smoke_only=False):
    import reporting
    kit, _=plan.paths(root)
    env=current_environment(kit,protocol['mode'])
    env['protocol_sha256']=digest_protocol(root)
    check_qualification(root, env)
    approve = root/'research_authorization.json'
    if approve.exists():
        require(js(approve)['cap']==cap and js(approve)['protocol_sha256']==digest_protocol(root),
                'Resume must use the original cumulative call cap.')
    else:
        write_once(approve, dict(cap=cap,protocol_sha256=digest_protocol(root),utc=utc().isoformat()))
    worker=make_worker(root, protocol, authorization,cap)
    dr=plan.dr_for(root)
    ph=digest_protocol(root)
    trials=root/'trials'
    trials.mkdir(mode=0o700,exist_ok=True)
    smoke_gate=root/'qualification'/'CAMPAIGN_SMOKE.json'
    reserved_slots={e['slot_id'] for e in worker.events if e['event']=='reserve' and not e['slot_id'].startswith('PROBE')}
    require(all((trials/sid).is_dir() for sid in reserved_slots),
            'Reserved research trial directory is missing. Preserve the ledger and collect.')
    prior=any(trials.iterdir()) or bool(reserved_slots)
    if prior and not resume and not (smoke_gate.exists() and len(list(trials.iterdir()))==4):
        raise Stop('Existing research attempts. Use --resume with the original limits.')
    if prior:
        with tempfile.TemporaryDirectory(prefix='overnight-resume-') as temp:
            archive=checkpoint_export(root,temp)
            require(reporting.check_archive(archive)['integrity_failures']==0,'Existing research failed the integrity audit.')
    # Admit a complete matched block before starting any of its remaining slots.
    for start in range(0,len(rows),4):
        if protocol['mode']=='fresh':
            plan.load(root)  # Recheck original sources, code and approvals before each matched block.
        block=rows[start:start+4]
        pending=[s for s in block if not (trials/s['slot_id']).exists()]
        if pending:
            worker.guard(sum(s['max_calls'] for s in pending))
        for s in block:
            c=cases[s['case_id']]
            d=trials/s['slot_id']
            if d.exists():
                continue  # All attempts, including interrupted ones, are terminal for this slot.
            worker.guard()
            call=lambda pkt, slot=s['slot_id']:worker.call(slot,pkt)
            final=policy.execute_trial(d,s,c,plan.case_data(root,c),dr,ph,call,mode=protocol['mode'])
            policy.verify_trial(d,s,c,plan.case_data(root,c),dr,ph,mode=protocol['mode'])
            print('%s %s %s %s' % (s['slot_id'],s['case_id'],s['arm'],final.get('failure_category') or final.get('final_disposition','sealed')),flush=True)
        if start==0:
            if not smoke_gate.exists():
                with tempfile.TemporaryDirectory(prefix='overnight-smoke-') as d:
                    path=checkpoint_export(root,d)
                    stats=valid_snapshot(path,protocol,4,len(cases))
                    pilot_zip_hash=sha(path.read_bytes())
                # Check for a provider error or loss of cost coverage even on the last pilot call.
                worker.guard(0)
                technical, feedback=set(),False
                for s in block:
                    c=cases[s['case_id']]
                    f,ev=policy.verify_trial(trials/s['slot_id'],s,c,plan.case_data(root,c),dr,ph,mode=protocol['mode'])
                    if f['valid_model_decisions']:
                        technical.add('object' if s['arm'] in ('A','C') else 'index')
                    if any(e['event']=='model_request' and e['packet']['observations']
                           and j+1<len(ev) and ev[j+1]['event']=='decision' and ev[j+1]['valid'] for j,e in enumerate(ev)):
                        feedback=True
                require(len(technical)==2, 'SMOKE STOP. Both encodings must produce a valid research decision before automatic continuation.')
                require(feedback, 'SMOKE STOP. First block did not show a verified model decision after tool feedback.')
                write_once(smoke_gate,dict(protocol_sha256=ph, slots=[s['slot_id'] for s in block],
                           verified=stats['verified'],feedback=True,archive_sha256=pilot_zip_hash,
                           ledger_head=worker.events[-1]['hash'],utc=utc().isoformat()))
                info=resources(worker.events)
                left=len(rows)-4
                allowance=cap-info['attempts']
                wall_left=(dt.datetime.fromisoformat(authorization['deadline_utc'])-utc()).total_seconds()/3600
                if protocol['mode']=='fresh':
                    print('%d research slots left | %d calls left under authorization | %.2f hours until deadline | reported cost so far $%.4f' %
                          (left,allowance,wall_left,info['reported_usd']),flush=True)
                print('SMOKE PASS | guarded probes, all four live policies, feedback, independent scoring and ZIP read-back passed.' if protocol['mode']=='fresh' else 'MOCK SMOKE PASS | all four policies and export verified.',flush=True)
            if smoke_only:
                break
    return len(rows)
