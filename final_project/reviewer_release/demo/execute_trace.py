#!/usr/bin/env python3
"""Re-execute the evidence tools and independent checks with original recorded model decisions.
No model calls. Exact available numeric request reconstruction, not a provider-envelope replay.
"""
import sys
sys.dont_write_bytecode = True
from export_evidence import check, policy
from validate import verify_trace, verify_diagnostic, runtime_cases


def execute(data, key):
    check(key in data['traces'], 'Unknown trace key')
    trace = data['traces'][key]
    check(not trace['case_id'].startswith('C'), 'Exact request reconstruction requires a diagnostic trace')
    cases = runtime_cases()
    verify_trace(trace,cases)
    steps=[]
    case,fixture=cases[trace['case_id']]
    verify_diagnostic(trace,case,fixture,steps)
    ref=next(x for x in data['fixtures'] if x['id']==trace['case_id'])
    last=trace['events'][-1]; final=last['decision'] if last['event']=='decision' and last['valid'] else None
    checked=steps[-1];complete=set(ref['required_tools'])<=set(checked['observed_tools'])
    diagnosis=(final['target'] or 'needs_human') if final else None
    numerical=checked['output']; numerical_answer=(numerical['target'] or 'needs_human') if numerical else None
    supported=bool(final is not None and complete and diagnosis==ref['expected'] and numerical_answer==ref['expected'])
    archived=trace['evaluation'].get('supported_success',trace['evaluation'].get('reviewed_endpoint'))=='True'
    check(supported==archived,'Recomputed support differs from recorded endpoint: '+key)
    return {'trace':key,'case':trace['case_id'],'mode':'re-execution with recorded model decisions','new_model_calls':0,'source':trace['source'],'source_file_sha256':trace['source_file_sha256'],'verification_scope':'Reconstructed requests checked against archived hashes; actual deterministic dispatch and independent numerical evaluation; not original private provider envelopes or image/mask inference.','steps':steps,'result':{'diagnosis':diagnosis,'expected':ref['expected'],'required_evidence_complete':complete,'missing_required_tools':[t for t in ref['required_tools'] if t not in checked['observed_tools']], 'supported':supported,'archived_supported':archived,'overall_gate_status':checked['overall_gate_status'],'checks_reexecuted':sum(s['stage']=='Python tool execution' for s in steps),'packet_hashes_verified':sum(s['stage']=='model request' for s in steps)}}


def execute_all(data):
    return {k:execute(data,k) for k,t in data['traces'].items() if not t['case_id'].startswith('C')}
