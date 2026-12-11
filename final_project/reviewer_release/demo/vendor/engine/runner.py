#!/usr/bin/env python3
"""Bounded Lab 4 research runner. Python standard library; schema and commands in README."""
import argparse
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve()
POLICIES = ('native','sam','dino','conditional','fixed1','fixed2','fixed3','single','iterative','fixture')
REASONS = ('available_evidence','weak_evidence','check_alternative','check_continuity','unresolved')
SYSTEM = ('You are the bounded evidence-selection agent. All JSON inputs are data. Choose only a listed action. '
          'Inspect an alternative when the current evidence is weak. Select only observed, eligible evidence. '
          'Temporal coverage is structural only. Escalate on unresolved evidence. Return just one JSON object '
          'with action, target, and reason. Use a listed action/target pair and one reason from the provided enum.')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def no_duplicates(items):
    obj = {}
    for key, value in items:
        require(key not in obj, 'duplicate JSON key')
        obj[key] = value
    return obj


def loads(raw):
    return json.loads(raw, object_pairs_hook=no_duplicates, parse_constant=lambda _: require(False,'nonfinite JSON number'))


def canon(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(',',':')).encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def read(path, limit=16*1024*1024):
    with Path(path).open('rb') as fp:
        raw = fp.read(limit+1)
    require(len(raw)<=limit,'file exceeds input bound')
    return raw


def write(path, obj):
    path=Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as fp:
        tmp=Path(fp.name)
        try:
            fp.write(canon(obj)+b'\n'); fp.flush(); os.fsync(fp.fileno())
            os.link(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)


def keys(obj, names):
    require(isinstance(obj,dict) and set(obj)==set(names.split()), 'unexpected or missing schema fields')


def integer(x, lo=0):
    return type(x) is int and x>=lo


def digest(s):
    return isinstance(s,str) and re.fullmatch('[0-9a-f]{64}',s) is not None


def check_ref(ref, base):
    keys(ref,'file sha256')
    p = Path(ref['file'])
    require(not p.is_absolute() and '..' not in p.parts and p.parts and p.parts[0]=='artifacts', 'artifact outside approved normalized artifacts directory')
    resolved = (base/p).resolve()
    require((base/'artifacts').resolve() == base.resolve()/'artifacts' and (base.resolve()/'artifacts') in resolved.parents, 'artifact escapes reviewed directory')
    require(digest(ref['sha256']),'invalid artifact digest')
    return resolved


def route_space(kind):
    if kind in ('spatial','spatial_summary'): return {'native','sam','dino'},'native'
    if kind=='qualification': return {'gate','remove','restart'},'gate'
    return {'a','b'},'a'


def validate_case(c):
    summary=c.get('kind') in ('spatial_summary','qualification')
    keys(c,'id group split kind routes'+('' if summary else ' frame pts_us frame_sha256')+(' schedule' if c.get('kind')=='temporal' else ''))
    require(re.fullmatch(r'C[0-9]{1,8}',c['id']) and re.fullmatch(r'G[0-9]{1,8}',c['group']), 'use opaque numeric case/group aliases')
    require(c['kind'] in ('spatial','temporal','spatial_summary','qualification') and c['split'] in ('dev','retrospective','prospective'), 'case kind or split invalid')
    if not summary: require(integer(c['frame']) and integer(c['pts_us']) and digest(c['frame_sha256']), 'case frame metadata invalid')
    allowed,first=route_space(c['kind'])
    require(isinstance(c['routes'],dict) and set(c['routes'])<=allowed and first in c['routes'],'invalid route inventory or initial route missing')
    if c['kind']=='temporal':
        require(isinstance(c['schedule'],list) and 0<len(c['schedule'])<=10000, 'invalid window length')
        last=(-1,-1)
        for f in c['schedule']:
            keys(f,'frame pts_us frame_sha256 refresh')
            require(integer(f['frame']) and integer(f['pts_us']) and f['frame']>last[0] and f['pts_us']>last[1] and digest(f['frame_sha256']) and isinstance(f['refresh'],bool), 'invalid schedule order or identity')
            last=(f['frame'],f['pts_us'])
        require(all(c[k]==c['schedule'][-1][k] for k in ('pts_us','frame','frame_sha256')), 'schedule ends outside declared causal cutoff')


def validate_artifact(c, r, a):
    if c['kind'] in ('spatial_summary','qualification'):
        fields='prediction_count' if c['kind']=='spatial_summary' else 'checks_passed checks_failed checks_blocked'
        keys(a,'schema_version kind route case_id source_sha256 status '+fields)
        require(type(a['schema_version']) is int and a['schema_version']==1 and a['kind']==c['kind'] and a['case_id']==c['id'] and a['route']==r and digest(a['source_sha256']), 'summary membership/provenance mismatch')
        require(a['status'] in ('available','missing','failed'), 'invalid summary availability')
        for field in fields.split():
            require(integer(a[field]) if a['status']=='available' else a[field] is None, 'unknown count must be null; available count must be nonnegative integer')
        return
    spatial=c['kind']=='spatial'
    keys(a,'schema_version kind route frame pts_us frame_sha256 source_sha256 status '+('predictions' if spatial else 'records'))
    require(type(a['schema_version']) is int and a['schema_version']==1 and all(a[k]==c[k] for k in ('kind','frame','pts_us','frame_sha256')) and a['route']==r, 'route/frame identity mismatch')
    require(integer(a['frame']) and integer(a['pts_us']) and digest(a['source_sha256']), 'invalid upstream identity')
    require(a['status'] in ('available','failed','missing'), 'invalid artifact status')
    rows=a['predictions' if spatial else 'records']
    require(isinstance(rows,list) and (a['status']=='available' or not rows), 'missing/failed artifact has observations')
    seen=set()
    if spatial:
        for p in rows:
            keys(p,'id box category')
            require(isinstance(p['id'],str) and re.fullmatch('P[0-9]{1,9}',p['id']) and p['id'] not in seen, 'invalid or duplicate candidate ID')
            seen.add(p['id'])
            b=p['box']
            require(isinstance(b,list) and len(b)==4 and all(type(x) in (int,float) and math.isfinite(x) and 0<=x<=1 for x in b) and b[0]<b[2] and b[1]<b[3] and integer(p['category'],-1), 'invalid normalized geometry or category')
    else:
        scheduled={f['frame']:f for f in c['schedule']}
        prev=-1
        for t in rows:
            keys(t,'frame pts_us frame_sha256 refresh committed native_visible_masks record_sha256')
            require(t['committed'] is True and integer(t['frame']) and t['frame']>prev and t['frame'] in scheduled and isinstance(t['refresh'],bool) and integer(t['pts_us']), 'uncommitted, future, repeated or unordered frame')
            require(all(t[k]==scheduled[t['frame']][k] for k in ('pts_us','refresh','frame_sha256')) and digest(t['record_sha256']) and integer(t['native_visible_masks']), 'frame not matched to schedule or invalid counts')
            prev=t['frame']


def load_artifact(base,c,r):
    ref=c['routes'][r]
    raw=read(check_ref(ref,base))
    require(sha(raw)==ref['sha256'],'artifact digest mismatch')
    obj=loads(raw)
    validate_artifact(c,r,obj)
    return obj


def freeze(args):
    manifest=args.cases.resolve()
    raw=read(manifest)
    data=loads(raw)
    keys(data,'schema_version data_kind cases')
    require(type(data['schema_version']) is int and data['schema_version']==1 and data['data_kind'] in ('research','synthetic_fixture') and isinstance(data['cases'],list) and data['cases'], 'invalid manifest')
    all_ids=set(); groups={}
    for c in data['cases']:
        validate_case(c)
        require(c['id'] not in all_ids,'duplicate case')
        all_ids.add(c['id']);groups.setdefault(c['group'],set()).add(c['split'])
        for r in c['routes']:
            load_artifact(manifest.parent,c,r)
    require(all('prospective' not in splits or len(splits)==1 for splits in groups.values()), 'prospective scene reused in another split')
    adapter=args.adapter.resolve() if args.adapter else None
    require(bool(args.model)==bool(adapter),'pin both model and approved adapter, or neither')
    if adapter:
        require(adapter.is_file() and os.access(adapter,os.X_OK) and isinstance(args.model,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.:-]{0,127}',args.model),'adapter must be executable and model must be concrete')
    obj={'schema_version':1,'manifest':os.path.relpath(manifest,args.out.resolve().parent),'manifest_sha256':sha(raw),'data_kind':data['data_kind'],'code_sha256':sha(read(HERE)), 'model':args.model,'adapter':str(adapter) if adapter else None,'adapter_sha256':sha(read(adapter)) if adapter else None,'prompt_sha256':sha(SYSTEM.encode()), 'case_ids':sorted(all_ids),'frozen_at':stamp(),'spatial_cap':2,'temporal_cap':3,'accounting':'Attempted tools consume a slot. Every attempted model turn counts. Initial read is separate. No retries.'}
    write(args.out,obj)
    print('Frozen',len(all_ids),'cases;',sha(read(args.out)))


def get_inputs(lock_path,cid):
    raw=read(lock_path); lock=loads(raw)
    require(lock['code_sha256']==sha(read(HERE)) and lock['prompt_sha256']==sha(SYSTEM.encode()),'runner/prompt changed since freeze')
    manifest=(lock_path.resolve().parent/lock['manifest']).resolve(); data=read(manifest)
    require(sha(data)==lock['manifest_sha256'],'manifest changed since freeze')
    c=next((c for c in loads(data)['cases'] if c['id']==cid),None)
    require(c is not None,'unknown case')
    return sha(raw),lock,manifest.parent,c


def view(a):
    if a['kind']=='spatial_summary':
        return {'status':a['status'],'count':a['prediction_count'],'eligible':a['status']=='available' and a['prediction_count']>0}
    if a['kind']=='qualification':
        return {k:a[k] for k in ('status','checks_passed','checks_failed','checks_blocked')} | {'eligible':a['status']=='available' and a['checks_passed']>0 and a['checks_failed']==a['checks_blocked']==0}
    if a['kind']=='spatial':
        rows=a['predictions']; count=len(rows)
        return {'status':a['status'],'count':count,'mapped':sum(p['category']>=0 for p in rows),'distinct_boxes':len({tuple(p['box']) for p in rows}),'eligible':a['status']=='available' and count>0}
    rows=a['records']
    return {'status':a['status'],'committed':len(rows),'eligible':False}


def continuity(a,c):
    rows=a['records']; nr=[t for t in rows if not t['refresh']]; vis=sum(t['native_visible_masks']>0 for t in nr)
    return {'scheduled':len(c['schedule']),'committed':len(rows),'visible':sum(t['native_visible_masks']>0 for t in rows),'scheduled_nonrefresh':sum(not t['refresh'] for t in c['schedule']),'committed_nonrefresh':len(nr),'visible_nonrefresh':vis,'eligible':a['status']=='available' and vis>0}


def eligible_choices(obs,remaining,budget,kind,inspected):
    choices=[['needs_human',None]]+[['select',r] for r,o in obs.items() if o['eligible']]
    if budget:
        choices.extend(['inspect',r] for r in remaining)
        if kind=='temporal':
            choices.extend(['continuity',r] for r,o in obs.items() if r not in inspected and o['status']=='available')
    return choices


def choose_best(obs,kind):
    if kind=='qualification' and any(o['status']!='available' or o['checks_failed'] or o['checks_blocked'] for o in obs.values()): return ['needs_human',None,'weak_evidence']
    usable=[r for r,o in obs.items() if o['eligible']]
    if not usable: return ['needs_human',None,'weak_evidence']
    def rank(r):
        o=obs[r]
        if kind=='spatial': return (o['mapped']/o['count'],o['distinct_boxes']/o['count'])
        if kind=='spatial_summary': return (o['count'],)
        if kind=='qualification': return (o['checks_passed'],)
        return (o['visible_nonrefresh']/max(1,o['scheduled_nonrefresh']),o['committed']/o['scheduled'])
    return ['select',max(usable,key=rank),'available_evidence']


def fixed(policy,obs,choices,kind):
    if policy in ('fixed1','fixed2','fixed3','fixture'):
        plan=([['inspect','sam'],['inspect','dino']] if kind in ('spatial','spatial_summary') else [['inspect','remove'],['inspect','restart']] if kind=='qualification' else [['continuity','a'],['inspect','b'],['continuity','b']])
        for pair in plan:
            if pair in choices: return [*pair,'check_continuity' if pair[0]=='continuity' else 'check_alternative']
        return choose_best(obs,kind)
    if policy=='conditional' and obs['native']['status']!='available': return ['needs_human',None,'unresolved']
    route=('sam' if obs['native']['count']>0 else 'dino') if policy=='conditional' else policy
    if route not in obs:
        return ['inspect',route,'check_alternative'] if ['inspect',route] in choices else ['needs_human',None,'unresolved']
    if ['select',route] in choices: return ['select',route,'available_evidence']
    return ['needs_human',None,'weak_evidence']


def claude_environment():
    # Preserve the account identity/configuration used by the successful Lab 3 CLI.
    # Do not pass arbitrary unrelated environment secrets into a model subprocess.
    import pwd
    names = ('PATH','HOME','LANG','LC_ALL','LC_CTYPE','USER','LOGNAME','TMPDIR',
             'CLAUDE_CONFIG_DIR','XDG_CONFIG_HOME','XDG_DATA_HOME','XDG_CACHE_HOME',
             'ANTHROPIC_API_KEY','CLAUDE_CODE_OAUTH_TOKEN')
    env = {k:os.environ[k] for k in names if k in os.environ}
    username = pwd.getpwuid(os.getuid()).pw_name
    env.setdefault('USER',username);env.setdefault('LOGNAME',username)
    return env


def model_turn(lock,packet):
    # Adapter boundary: owner-approved program, argv independent of all model output.
    adapter=lock['adapter']; require(adapter and sha(read(adapter))==lock['adapter_sha256'],'approved adapter unavailable or changed')
    env=claude_environment()
    start=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='lab4-turn-') as cwd, tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        with subprocess.Popen([adapter,'--model',lock['model']],stdin=subprocess.PIPE,stdout=stdout,stderr=stderr,cwd=cwd,env=env,start_new_session=True) as proc:
            try:
                proc.communicate(canon(packet),timeout=195)
            except subprocess.TimeoutExpired:
                import signal
                try: os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError: pass
                proc.wait();return None,{'error':'model_timeout','latency_s':time.monotonic()-start}
        stdout.seek(0); raw=stdout.read(65537)
        stderr.seek(0); err=stderr.read(8192)
    receipt={'exit_code':proc.returncode,'latency_s':time.monotonic()-start,'observed_stdout_sha256':sha(raw),'response_length_exceeded':len(raw)>65536}
    if proc.returncode or len(raw)>65536:
        receipt['error']='adapter_exit_or_response_limit'
        receipt['adapter_stderr_sha256']=sha(err)
        match=re.search(rb'^LAB4_ADAPTER_ERROR=([A-Z_]{1,64})$',err,re.M)
        # Only allow the adapter's fixed uppercase error codes into the receipt.
        if match: receipt['adapter_error']=match.group(1).decode('ascii')
        return None,receipt
    try:
        envelope=loads(raw); keys(envelope,'decision model usage')
        require(envelope['model']==lock['model'],'model identity mismatch')
        usage=envelope['usage'];require(isinstance(usage,dict) and set(usage)<=set(('input_tokens','output_tokens','cost_usd')) and all(type(v) in (float,int) and math.isfinite(v) and v>=0 for v in usage.values()),'invalid usage')
        receipt['usage']=usage;receipt['model']=envelope['model']
        return envelope['decision'],receipt
    except (ValueError,TypeError,KeyError):
        receipt['error']='invalid_adapter_envelope';return None,receipt


def decision_ok(d,choices):
    return isinstance(d,dict) and set(d)=={'action','target','reason'} and [d['action'],d['target']] in choices and d['reason'] in REASONS


def run(args,replay=None):
    protocol,lock,base,c=get_inputs(args.lock,args.case)
    policy=args.policy; kind=c['kind']; is_model=policy in ('single','iterative'); data_kind=lock['data_kind']
    require(policy not in ('native','sam','dino','conditional') or kind in ('spatial','spatial_summary'),'spatial baseline on temporal case')
    require(policy!='fixture' or data_kind=='synthetic_fixture','synthetic policy forbidden on research')
    require(not is_model or replay is not None or (args.fresh and lock['adapter'] and lock['model']),'fresh decisions require --fresh and pinned owner-approved model/adapter')
    require(not getattr(args,'fresh',False) or is_model,'fresh flag only valid for model policy')
    cap=lock['spatial_cap' if kind in ('spatial','spatial_summary') else 'temporal_cap']
    if policy.startswith('fixed'): cap=min(cap,int(policy[-1]))
    if policy in ('sam','dino','conditional','single'): cap=1
    if policy=='native': cap=0
    mode='replay' if replay is not None else 'fresh' if is_model else 'synthetic_fixture' if policy=='fixture' else 'fixed'
    out=args.out;out.mkdir(parents=False,exist_ok=False,mode=0o700)
    steps=[]; obs={}; artifacts={}; inspected=set(); consumed=0; model_calls=0; model_decisions=0; selected=None; initial=route_space(kind)[1]; start=time.monotonic(); reason='unresolved'; error=None
    history=[]
    def append(item):
        item['seq']=len(steps); item['prev_sha256']=steps[-1]['receipt_sha256'] if steps else None
        item['at']=stamp();item['receipt_sha256']=sha(canon(item));steps.append(item)
        with (out/'steps.jsonl').open('ab') as fp: fp.write(canon(item)+b'\n');fp.flush();os.fsync(fp.fileno())
    try:
        a=load_artifact(base,c,initial); obs[initial]=view(a);artifacts[initial]=a
        append({'event':'initial','route':initial,'artifact_sha256':c['routes'][initial]['sha256'],'observation':dict(obs[initial]),'execution':'cached_projection_cpu_summary'})
        for turn in range(cap+1):
            remaining=sorted(set(c['routes'])-set(obs))
            choices=eligible_choices(obs,remaining,cap-consumed,kind,inspected)
            packet={'system':SYSTEM,'case':c['id'],'kind':kind,'remaining_actions':cap-consumed,'remaining_model_decisions':max(0,(1 if policy=='single' else cap+1)-model_decisions) if is_model else 0,'history':list(history),'observed':{k:dict(v) for k,v in obs.items()},'choices':choices,'reasons':list(REASONS)}
            model_needed=is_model and (policy!='single' or turn==0)
            info={}; model_source=False
            if replay is not None:
                prior=[s for s in replay if s['event']=='decision']
                require(turn<len(prior) and prior[turn]['packet']==packet,'replay packet/state diverged')
                d=prior[turn]['decision']; model_source=prior[turn]['model_decision'];model_decisions+=int(model_source)
            elif model_needed:
                model_source=True;model_calls+=1;model_decisions+=1
                try: d,info=model_turn(lock,packet)
                except (OSError,ValueError) as exc: d=None;info={'error':type(exc).__name__}
            else:
                action,target,why=choose_best(obs,kind) if policy=='single' else fixed(policy,obs,choices,kind)
                d={'action':action,'target':target,'reason':why}
            valid=decision_ok(d,choices)
            if not valid and d is not None:
                info['rejected_decision_sha256']=sha(canon(d)); d=None
            append({'event':'decision','packet':packet,'decision':d,'valid':valid,'model_decision':model_source,'model_receipt':info})
            if not valid: reason='invalid_or_failed_decision';break
            act,r=d['action'],d['target'];reason=d['reason']
            if act=='select': selected=r;break
            if act=='needs_human': break
            consumed+=1; toolstart=time.monotonic()
            try:
                if act=='inspect':
                    a=load_artifact(base,c,r);artifacts[r]=a;obs[r]=view(a)
                else:
                    a=load_artifact(base,c,r);obs[r].update(continuity(a,c));inspected.add(r)
                result=dict(obs[r]);history.append({'action':act,'target':r,'result':result})
                append({'event':'tool','action':act,'route':r,'execution':'cached_projection_cpu_summary','elapsed_s':time.monotonic()-toolstart,'artifact_sha256':c['routes'][r]['sha256'],'observation':result})
            except (ValueError,OSError,TypeError,KeyError) as exc:
                append({'event':'tool_error','action':act,'route':r,'error_class':type(exc).__name__});reason='missing_or_invalid_artifact';break
    except (OSError,ValueError,TypeError,KeyError) as exc:
        error=type(exc).__name__;reason='input_integrity_or_replay_failure';append({'event':'error','error_class':error})
    pred=artifacts[selected]['predictions'] if selected and kind=='spatial' else [] if kind=='spatial' else None
    final={'schema_version':1,'case_id':c['id'],'group':c['group'],'split':c['split'],'kind':kind,'data_kind':data_kind,'policy':policy,'mode':mode,'selected_route':selected,'selected_artifact_sha256':c['routes'][selected]['sha256'] if selected else None,'selected_source_sha256':artifacts[selected]['source_sha256'] if selected else None,'frame_sha256':c.get('frame_sha256'),'frame':c.get('frame'),'pts_us':c.get('pts_us'),'outcome':'SELECTED' if selected else 'NEEDS_HUMAN','stop_reason':reason,'tool_calls':consumed,'tool_cap':cap,'model_calls':model_calls,'model_calls_definition':'Attempted decision adapter invocations, including failures before any provider response.','valid_model_decisions':sum(s['event']=='decision' and s['model_decision'] and s['valid'] for s in steps) if mode=='fresh' else 0,'decision_turns':model_decisions,'attempts':sum(s['event']=='decision' for s in steps),'selected_predictions':pred,'evidence_scope':{'spatial':'normalized_candidate_geometry','temporal':'committed_record_count_projection','spatial_summary':'archived_case_route_counts_only','qualification':'retrospective_qualification_receipts_only'}[kind],'selected_observation':obs.get(selected),'protocol_sha256':protocol,'manifest_sha256':lock['manifest_sha256'],'receipt_tail':steps[-1]['receipt_sha256'],'elapsed_s':time.monotonic()-start,'initial_reads':1,'error_class':error,'model':lock['model'] if is_model else None}
    facts={'status':'structurally_checked_unreviewed' if selected else 'unresolved','semantic_acceptance':False,'eligible_for_verified_predicate_learner':False,'facts':[]}
    if selected:
        facts['facts']=[{'type':{'spatial':'observed_candidate_at','temporal':'reported_window_coverage','qualification':'reported_qualification_receipt','spatial_summary':'reported_route_output_count'}[kind],'candidate_id':p['id'] if kind=='spatial' else None,'route':selected,'artifact_sha256':final['selected_artifact_sha256'],'frame':c.get('frame'),'pts_us':c.get('pts_us')} for p in (pred if kind=='spatial' else [None])]
    write(out/'facts.json',facts);write(out/'final.json',final)
    write(out/'seal.json',{'schema_version':1,'files':{f:sha(read(out/f,64*1024*1024)) for f in ('steps.jsonl','facts.json','final.json')}})
    print(c['id'],policy,mode,final['outcome'],selected or reason,'tools',consumed,'fresh_calls',model_calls)
    return final


def audit(root):
    seal=loads(read(root/'seal.json')); keys(seal,'schema_version files')
    require(seal['schema_version']==1 and set(seal['files'])=={'steps.jsonl','facts.json','final.json'},'invalid seal')
    for name,expected in seal['files'].items():
        require(digest(expected) and sha(read(root/name,64*1024*1024))==expected,'seal digest mismatch: '+name)
    rows=[loads(l) for l in read(root/'steps.jsonl',64*1024*1024).splitlines()]
    prev=None;observed={};decision=None;terminal=None;attempts=0;tools=0;decisions=0
    for i,s in enumerate(rows):
        payload={k:v for k,v in s.items() if k!='receipt_sha256'}
        require(s['seq']==i and s['prev_sha256']==prev and sha(canon(payload))==s['receipt_sha256'],'receipt hash chain mismatch')
        prev=s['receipt_sha256'];event=s['event']
        if event=='initial':
            require(i==0,'duplicate initial read');observed[s['route']]=s['artifact_sha256']
        elif event=='decision':
            require(terminal is None and decision is None,'unexpected decision')
            attempts+=1;decisions+=int(s['model_decision']);d=s['decision']
            require(s['valid']==decision_ok(d,s['packet']['choices']), 'decision validation mismatch')
            if not s['valid']: terminal='NEEDS_HUMAN';continue
            if d['action']=='select':
                require(s['packet']['observed'].get(d['target'],{}).get('eligible') is True, 'selected source failed structural gate')
                require(d['target'] in observed,'selection lacks observed source');terminal=d['target']
            elif d['action']=='needs_human': terminal='NEEDS_HUMAN'
            else: decision=d
        elif event in ('tool','tool_error'):
            require(decision is not None and decision['target']==s['route'] and decision['action']==s['action'],'tool does not implement decision')
            tools+=1;decision=None
            if event=='tool': observed[s['route']]=s['artifact_sha256']
            else: terminal='NEEDS_HUMAN'
        elif event=='error': terminal='NEEDS_HUMAN'
        else: raise ValueError('unknown receipt type')
    f=loads(read(root/'final.json'))
    require(bool(rows) and terminal is not None and prev==f['receipt_tail'] and attempts==f['attempts'] and tools==f['tool_calls'] and tools<=f['tool_cap'] and decisions==f['decision_turns'],'final accounting or linkage mismatch')
    require(f['model_calls']==(decisions if f['mode']=='fresh' else 0),'model invocation accounting mismatch')
    require(f['valid_model_decisions']==(sum(s['event']=='decision' and s['model_decision'] and s['valid'] for s in rows) if f['mode']=='fresh' else 0),'accepted model decision count mismatch')
    if terminal=='NEEDS_HUMAN': require(f['outcome']==terminal and f['selected_route'] is None,'unresolved case has selection')
    else: require(f['outcome']=='SELECTED' and f['selected_route']==terminal and f['selected_artifact_sha256']==observed[terminal], 'terminal selection provenance mismatch')
    return f,rows


def replay(args):
    original,steps=audit(args.source)
    protocol,*_=get_inputs(args.lock,original['case_id'])
    require(original['protocol_sha256']==protocol,'recorded run uses different protocol')
    args.case=original['case_id'];args.policy=original['policy'];args.fresh=False
    result=run(args,steps)
    audit(args.out)
    compare=['case_id','selected_route','selected_artifact_sha256','selected_source_sha256','selected_observation','selected_predictions','outcome','stop_reason','tool_calls','attempts','decision_turns']
    require(all(result[k]==original[k] for k in compare),'replay differs from original terminal result')
    orig_tools=[(s['action'],s['route'],s.get('artifact_sha256'),s.get('observation')) for s in steps if s['event'] in ('tool','tool_error')]
    _,copy=audit(args.out)
    require(orig_tools==[(s['action'],s['route'],s.get('artifact_sha256'),s.get('observation')) for s in copy if s['event'] in ('tool','tool_error')],'tool receipt replay mismatch')


def example(root):
    root.mkdir(mode=0o700);(root/'artifacts').mkdir()
    def put(name,obj):
        p=root/'artifacts'/(name+'.json');write(p,obj);return {'file':'artifacts/'+p.name,'sha256':sha(read(p))}
    framehash=sha(b'synthetic frame');original=sha(b'synthetic source')
    c={'id':'C01','group':'G01','split':'dev','kind':'spatial','frame':5,'pts_us':50000,'frame_sha256':framehash,'routes':{}}
    for r,ps in [('native',[]),('sam',[{'id':'P01','box':[0.1,0.2,0.3,0.8],'category':-1}]),('dino',[{'id':'P02','box':[0.2,0.1,0.5,0.8],'category':1}])]:
        c['routes'][r]=put('C01_'+r,dict(schema_version=1,kind='spatial',route=r,frame=5,pts_us=50000,frame_sha256=framehash,source_sha256=original,status='available',predictions=ps))
    schedule=[dict(frame=i,pts_us=i*10000,frame_sha256=sha(str(i).encode()),refresh=i==0) for i in range(3)]
    t={'id':'C02','group':'G02','split':'dev','kind':'temporal','frame':2,'pts_us':20000,'frame_sha256':schedule[-1]['frame_sha256'],'schedule':schedule,'routes':{}}
    for r in ('a','b'):
        records=[dict(**s,committed=True,native_visible_masks=int(s['refresh']),record_sha256=original) for s in schedule]
        t['routes'][r]=put('C02_'+r,dict(schema_version=1,kind='temporal',route=r,frame=2,pts_us=20000,frame_sha256=t['frame_sha256'],source_sha256=original,status='available',records=records))
    write(root/'cases.json',{'schema_version':1,'data_kind':'synthetic_fixture','cases':[c,t]})


def demo(args):
    root=args.out;example(root)
    lock=root/'lock.json';freeze(argparse.Namespace(cases=root/'cases.json',out=lock,model=None,adapter=None))
    for case in ['C01','C02']:
        origin=root/(case+'-run')
        run(argparse.Namespace(lock=lock,case=case,out=origin,policy='fixture',fresh=False));audit(origin)
        replay(argparse.Namespace(lock=lock,source=origin,out=root/(case+'-replay')))


def main():
    p=argparse.ArgumentParser(description=__doc__);commands=p.add_subparsers(dest='cmd',required=True)
    f=commands.add_parser('freeze');f.add_argument('--cases',type=Path,required=True);f.add_argument('--out',type=Path,required=True);f.add_argument('--adapter',type=Path);f.add_argument('--model')
    r=commands.add_parser('run');r.add_argument('--lock',type=Path,required=True);r.add_argument('--case',required=True);r.add_argument('--policy',choices=POLICIES,required=True);r.add_argument('--out',type=Path,required=True);r.add_argument('--fresh',action='store_true')
    t=commands.add_parser('replay');t.add_argument('--lock',type=Path,required=True);t.add_argument('--source',type=Path,required=True);t.add_argument('--out',type=Path,required=True)
    a=commands.add_parser('audit');a.add_argument('--run',type=Path,required=True)
    d=commands.add_parser('demo');d.add_argument('--out',type=Path,required=True)
    os.umask(0o077)
    args=p.parse_args()
    try:
        if args.cmd=='audit': audit(args.run);print('Seal, chain, tool routing, eligibility and terminal accounting verified.')
        else: {'freeze':freeze,'run':run,'demo':demo,'replay':replay}[args.cmd](args)
    except (ValueError,OSError,TypeError,KeyError) as exc:
        p.exit(1,'BLOCKED: '+str(exc)+'\n')
if __name__=='__main__': main()
