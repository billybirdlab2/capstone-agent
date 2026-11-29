#!/usr/bin/env python3
"""Owner commands for the ME295 overnight supplement. Run 'overnight.py --help'."""
import argparse
import collections
import contextlib
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import traceback

sys.dont_write_bytecode=True
import campaign as cam
import plan
import policy
import reporting

HERE = Path(__file__).resolve().parent
HOME = Path.home()
BASE = HOME/'ME295/lab4-private/overnight-ablation-v1_1'
KIT = HOME/'Downloads/ME295_Lab4_Course_Kit_v2_1'
RICH = HOME/'ME295/lab4-private/course-v21/rich'
SEED = 29520261129

def program_identity():
    return cam.sha(cam.canon({p.relative_to(HERE).as_posix():cam.sha(p.read_bytes())
                for p in sorted(HERE.rglob('*.py')) if '__pycache__' not in p.parts}))

def release_check():
    manifest=HERE/'SHA256SUMS.txt'
    cam.require(manifest.is_file(),'Missing kit manifest. Extract the complete distribution.')
    names=set()
    for line in manifest.read_text().splitlines():
        h,name=line.split('  ',1)
        path=(HERE/name).resolve(strict=True)
        cam.require(path.relative_to(HERE).as_posix()==name and name not in names
                    and cam.sha(path.read_bytes())==h, 'Distribution mismatch: '+name)
        names.add(name)
    actual={p.relative_to(HERE).as_posix() for p in HERE.rglob('*.py') if '__pycache__' not in p.parts}
    cam.require(actual<=names,'Unexpected Python source in the installed distribution.')

def test_kit(kit):
    cam.require(sys.version_info>=(3,9),'Python 3.9 or newer is required.')
    release_check()
    tool=kit/'lab4.py'
    cam.require(tool.is_file(),'Missing original v2.1 kit: '+str(tool))
    # Confirm module pins before the original test CLI imports its own modules.
    plan.original_modules(kit)
    env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', ME295_QUALIFIED_KIT=str(kit.resolve()/plan.V12), ME295_TEST_KIT=str(kit.resolve()), ME295_KIT=str(kit.resolve()),
             ME295_COURSE_KIT=str(kit.resolve()), TMPDIR=str(Path(tempfile.gettempdir()).resolve()))
    logs=[]
    for title,cmd in [('COURSE KIT',[sys.executable,'-B',str(tool),'test']),
                      ('OVERNIGHT UNIT TESTS',[sys.executable,'-B','-m','unittest','discover','-s',str(HERE/'tests'),'-p','test_*.py','-v'])]:
        print('Checking '+title+' ...',flush=True)
        p=subprocess.run(cmd,cwd=HERE,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        logs.append(title+'\n'+p.stdout)
        if p.returncode:
            print(p.stdout[-7000:],flush=True)
            raise cam.Stop(title+' failed. No research call was authorized by this check.')
        print('PASS '+title+' | '+', '.join(re.findall(r'Ran \d+ tests?',p.stdout)),flush=True)
    # Exercise the entire default schedule, original tool functions and actual export path in a separate fixture run.
    print('Rehearsing all 168 planned slots offline, including both probes, partial export and resume ...',flush=True)
    with tempfile.TemporaryDirectory(prefix='me295-rehearsal-') as tmp:
        root=Path(tmp).resolve()/'mock-run'
        out=Path(tmp)/'return'
        out.mkdir()
        # Rehearsal uses its own explicit mock protocol. It has no runtime route to a paid provider.
        with (Path(tmp)/'offline.log').open('w') as log, contextlib.redirect_stdout(log):
            p,rows,cases=plan.prepare_mock(root,kit,'full',SEED)
            cam.require(p['mode']=='mock','Unrecognized rehearsal mode.')
            cam.baselines(root,cases)
            cam.baseline_gate(root,p,cases)
            a=cam.auth(root,p,p['max_calls'],6,10,'fixture')
            cam.qualify(root,p,a)
            cam.research(root,p,rows,cases,a,p['max_calls'],smoke_only=True)
            archive=reporting.collect(root,downloads=out)
            cam.valid_snapshot(archive,p,4,len(cases))
            marker=root/'qualification'/'CAMPAIGN_SMOKE.json'
            cam.require(cam.js(marker)['feedback'],'Fixture pilot missed feedback.')
            cam.research(root,p,rows,cases,a,p['max_calls'],resume=True)
            archive=reporting.collect(root,downloads=out)
            end=cam.valid_snapshot(archive,p,168,17)
            tally=cam.resources(cam.read_ledger(root))
            cam.require(end['status']=='COMPLETE' and tally['attempts']==422 and not tally['uncertain'],
                        'Full offline rehearsal failed to traverse every maximum-budget slot.')
    print('OFFLINE REHEARSAL PASS | 168/168 verified | 17 baselines | 422 simulated calls | ZIP checked',flush=True)
    logs.append('OFFLINE REHEARSAL PASS | 168/168 verified | 17 baselines | 422 simulated calls | ZIP checked')
    return '\n'.join(logs)

def choose(args, creating=False):
    base=args.state_root.expanduser().resolve()
    protected=(args.rich_root.expanduser().resolve().parent, args.kit_root.expanduser().resolve(), HERE)
    def safe(p):
        return all(p!=q and q not in p.parents and p not in q.parents for q in protected)
    if args.run_dir:
        run=args.run_dir.expanduser().resolve()
        cam.require(safe(run),'Use a separate campaign directory outside course-v21 and both code kits.')
        if creating and not run.exists():
            return run
        cam.require(run.is_dir(),'Run directory unavailable: '+str(run))
        return run
    cam.require(safe(base),'Use a separate campaign state root.')
    if creating and getattr(args,'new_run',False):
        return base/cam.stamp()
    runs=sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith('.')) if base.is_dir() else []
    if not runs and creating:
        return base/cam.stamp()
    cam.require(len(runs)==1,'Choose an existing study with --run-dir. Candidates: '+(', '.join(map(str,runs)) if runs else 'none; use prepare or launch.'))
    return runs[0]

def readiness(root, kit):
    g=cam.js(root/'PREFLIGHT.json')
    cam.require(g['protocol_sha256']==cam.digest_protocol(root) and g['code']==program_identity()
                and g['tests_sha256']==cam.sha((root/'TEST_RESULTS.txt').read_bytes()) and g['rehearsal_verified']==168,
                'Readiness record unavailable or differs from the frozen campaign.')
    release_check()

def prepare(args, root):
    kit,rich=(p.expanduser().resolve() for p in (args.kit_root,args.rich_root))
    if (root/'protocol.json').is_file():
        p,rows,cases=plan.load(root)
        cam.require(p['mode']=='fresh' and p['profile']==args.profile and p['seed']==args.seed
                    and tuple(map(Path,plan.paths(root)))==(kit,rich),'Existing campaign differs. Use the original options.')
        if (root/'PREFLIGHT.json').exists():
            readiness(root,kit)
            return p,rows,cases
    else:
        cam.require(not root.exists(),'Incomplete or nonempty campaign directory. Preserve it. Use --new-run for a fresh preparation.')
    log=test_kit(kit)
    if not root.exists():
        p,rows,cases=plan.prepare(root,kit,rich,args.profile,args.seed)
    with cam.locked(root):
        cam.require(not (root/'authorization.json').exists(),'Cannot change readiness after authorization.')
        cam.baselines(root,cases)
        test_path=root/'TEST_RESULTS.txt'
        if not test_path.exists():
            with test_path.open('x') as fp:
                fp.write(log+'\n')
        cam.baseline_gate(root,p,cases)
        # Prove the actual morning delivery directory is writable on the owner host now.
        downloads=args.downloads.expanduser().resolve()
        downloads.mkdir(mode=0o700,parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=str(downloads),prefix='.me295-check-') as check:
            check.write(b'ME295')
            check.flush()
            os.fsync(check.fileno())
        cam.write_once(root/'PREFLIGHT.json',dict(protocol_sha256=cam.digest_protocol(root),code=program_identity(),
                       tests_sha256=cam.sha(test_path.read_bytes()),rehearsal_verified=168))
    print('Prepared '+str(root)+' | '+str(len(rows))+' fresh research slots | '+str(p['max_calls'])+' maximum total calls.',flush=True)
    return p,rows,cases

def collect(root,args):
    archive=reporting.collect(root,downloads=args.downloads.expanduser().resolve(),reveal=getattr(args,'reveal',False))
    check=reporting.check_archive(archive)
    print('RETURN ZIP: '+str(archive.resolve()),flush=True)
    print('Status: %s | verified %s / %s | supported successes %s | %s bytes | SHA256 %s' %
          (check['status'],check['verified'],check['scheduled'],check['successful'],archive.stat().st_size,cam.sha(archive.read_bytes())),flush=True)
    return check

def record_stop(root, error):
    if not (root/'protocol.sha256').is_file():
        return
    message=str(error)
    code='INTEGRITY_OR_SETUP'
    for candidate in ('CALL_LIMIT','TIME_LIMIT','COST_LIMIT','COST_UNKNOWN'):
        if candidate in message:
            code=candidate
            break
    else:
        if isinstance(error,KeyboardInterrupt):
            code='INTERRUPT'
        elif 'AUTH' in message:
            code='AUTH'
        elif 'transport' in message.lower() or 'TRANSPORT_BLOCKED' in message:
            code='TRANSPORT'
        elif 'qualif' in message.lower() or 'PROBE' in message:
            code='QUALIFICATION'
        elif 'smoke' in message.lower():
            code='SMOKE'
        elif isinstance(error,OSError):
            code='STORAGE'
    cam.write_once(root/'stops'/(cam.stamp()+'.json'),dict(code=code,utc=cam.utc().isoformat(),protocol_sha256=cam.digest_protocol(root)))

def status(root):
    p,rows,cases=plan.load(root)
    events=cam.read_ledger(root)
    totals=collections.defaultdict(collections.Counter)
    for s in rows:
        d=root/'trials'/s['slot_id']
        key='remaining'
        if (d/'seal.json').is_file():
            f=cam.js(d/'final.json')
            key='sealed_failure' if f.get('failure_category') else 'sealed'
        elif d.exists():
            key='interrupted'
        totals[(s['cohort'],s['arm'])][key]+=1
    for (group,arm),counts in sorted(totals.items()):
        print(group,arm,' '.join('%s=%s'%(k,counts[k]) for k in ('sealed','sealed_failure','interrupted','remaining')))
    r=cam.resources(events)
    print('Calls reserved:',r['attempts'],'| recognized receipts:',r['complete_receipts'],'| reported USD:',round(r['reported_usd'],6),'| missing cost:',r['unknown_cost'])
    if (root/'authorization.json').is_file():
        a=cam.js(root/'authorization.json')
        cap=cam.js(root/'research_authorization.json')['cap'] if (root/'research_authorization.json').exists() else 2
        print('Calls left under current authorization:',cap-r['attempts'],'| deadline UTC:',a['deadline_utc'],'| elapsed seconds:',int((cam.utc()-dt.datetime.fromisoformat(a['started_utc'])).total_seconds()))
    zips=sorted((root/'snapshots').rglob('*.zip'))
    print('Active worker:',cam.busy(root),'| latest snapshot:',str(zips[-1]) if zips else 'none')
    print('Study:',root)

def parser():
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest='action',required=True)
    for cmd in ('test','prepare','qualify','smoke','run','status','collect','launch'):
        q=subs.add_parser(cmd)
        q.add_argument('--kit-root',type=Path,default=KIT)
        q.add_argument('--rich-root',type=Path,default=RICH)
        q.add_argument('--state-root',type=Path,default=BASE)
        q.add_argument('--run-dir',type=Path)
        q.add_argument('--downloads',type=Path,default=HOME/'Downloads')
        if cmd in ('prepare','launch'):
            q.add_argument('--profile',choices=['full','reduced','core'],default='full')
            q.add_argument('--seed',type=int,default=SEED)
            q.add_argument('--new-run',action='store_true')
        if cmd in ('qualify','smoke','run','launch'):
            q.add_argument('--allow-fresh',action='store_true')
            q.add_argument('--max-hours',type=float,default=6)
            q.add_argument('--max-reported-usd',type=float,default=None)
        if cmd=='qualify':
            q.add_argument('--max-model-calls',type=int,required=True)
        if cmd in ('run','smoke','launch'):
            q.add_argument('--max-total-model-calls',type=int,required=True)
            q.add_argument('--resume',action='store_true')
        if cmd in ('collect','launch'):
            q.add_argument('--reveal',action='store_true')
    return p

def main():
    args=parser().parse_args()
    # Use the same kernel lock for competing default preparations. It releases on process death.
    if args.action in ('launch','prepare'):
        base=(args.run_dir.expanduser().resolve().parent if args.run_dir else args.state_root.expanduser().resolve())
        protected=(args.rich_root.expanduser().resolve().parent,args.kit_root.expanduser().resolve(),HERE)
        cam.require(not any(base==q or q in base.parents for q in protected),'Campaign state must be separate from course state and code.')
        with cam.locked(base):
            return dispatch(args)
    return dispatch(args)

def dispatch(args):
    os.umask(0o077)
    if args.action=='test':
        test_kit(args.kit_root.expanduser().resolve())
        return 0
    if args.action in ('qualify','run','smoke','launch'):
        cam.require(args.allow_fresh,'Research requires the explicit --allow-fresh flag and a call ceiling.')
    creating=args.action in ('prepare','launch')
    root=choose(args,creating)
    print('Study:',root,flush=True)
    if args.action=='status':
        status(root)
        return 0
    if args.action=='collect':
        with cam.locked(root):
            return int(collect(root,args)['status']=='BLOCKED')
    try:
        if creating:
            p,rows,cases=prepare(args,root)
            if args.action=='prepare':
                return 0
        with cam.locked(root):
            p,rows,cases=plan.load(root)
            cam.require(p['mode']=='fresh','Live commands require an authentic owner-prepared campaign.')
            readiness(root,plan.paths(root)[0])
            if args.action=='qualify':
                cam.require(args.max_model_calls==2,'Use --max-model-calls 2.')
            cap=p['max_calls'] if args.action=='qualify' else args.max_total_model_calls
            if args.action=='launch' and not args.resume:
                cam.require(cap==p['max_calls'],'Choose the matching profile before freezing: full 422, reduced 272, core 302.')
            print('Authorization: %s cumulative attempts including two probes | %s hours | reported-cost stop: %s.' %
                  (cap,args.max_hours, 'disabled (cost still recorded)' if args.max_reported_usd is None else '$'+str(args.max_reported_usd)),flush=True)
            a=cam.auth(root,p,cap,args.max_hours,args.max_reported_usd,
                       'qualification_only' if args.action=='qualify' else 'run')
            if args.action in ('qualify','launch'):
                cam.qualify(root,p,a)
            if args.action in ('smoke','run','launch'):
                cam.research(root,p,rows,cases,a,cap,args.resume,args.action=='smoke')
    except BaseException as error:
        try:
            if not cam.busy(root):
                record_stop(root,error)
        except (OSError,ValueError):
            pass
        raise
    finally:
        if args.action=='launch' and (root/'protocol.json').exists():
            was_stopping=sys.exc_info()[0] is not None
            try:
                with cam.locked(root):
                    result=collect(root,args)
                    cam.require(result['status']=='COMPLETE' and not result['integrity_failures'],
                                'Partial or blocked archive preserved. See the stop message and status.')
            except BaseException as problem:
                print('Final collection status:',str(problem),flush=True)
                if not was_stopping:
                    raise
    return 0

def stop_signal(_num,_frame):
    raise KeyboardInterrupt()

if __name__=='__main__':
    signal.signal(signal.SIGTERM,stop_signal)
    signal.signal(signal.SIGHUP,stop_signal)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('Stopped. Existing reservations and traces were retained. Use collect for partial results.',file=sys.stderr)
        sys.exit(130)
    except (ValueError,OSError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError) as error:
        print('STOP:',str(error),file=sys.stderr)
        sys.exit(1)
