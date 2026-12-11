#!/usr/bin/env python3
"""AI-assisted review of the original frozen 20-trace sample. Not student sign-off."""
import csv,json,collections,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def rows(p):
 with p.open() as f:return list(csv.DictReader(f))
def generate():
 base=rows(ROOT/'evidence/audit/MAST_AUDIT.csv'); study=rows(ROOT/'evidence/primary/results_by_case.csv'); out=[]
 for r in base:
  d=json.loads((ROOT/'evidence/audit/excerpts'/f"{r['sample_id']}.json").read_text()); a=next(x for x in study if all(x[k]==r[k] for k in ('case','trial','stage','policy')))
  assert d['source_trace_sha256']==r['trace_digest']; seq=str(d['events'][-1]['seq']); c=r['case']; loc=a['loc']; rev=a['reviewed']
  v=dict(sample_id=r['sample_id'],case=c,trial=r['trial'],source_trace_sha256=r['trace_digest'],review_state='AI_PROPOSED_NOT_HUMAN_CONFIRMED',proposed_status='NO_OBSERVED_FAILURE',failure_family='',mast_code='',mast_label='',severity='',occurrence='',detectability='',protection_layer='',proposed_fix='',step_reference='event '+seq+'; archived score row',observed_evidence='',notes='')
  if r['technical_status']=='SEALED_TECHNICAL_FAILURE':
   v.update(proposed_status='FAILURE',failure_family='response format',mast_code='1.1',mast_label='Disobey task specification',severity='2',occurrence='1',detectability='1',protection_layer='harness',proposed_fix='Constrain responses to a validated menu; retain invalid receipt and stop safely.',observed_evidence='First turn rejected as DECISION_INVALID_JSON; no inspection executed; NEEDS_HUMAN.',notes='Exact invalid response text is not released. Code is provisional; provider/transport origin cannot be excluded.')
  elif c=='C01' and loc=='0':
   v.update(proposed_status='FAILURE',failure_family='scientifically unsupported selection',mast_code='3.2',mast_label='No or incomplete verification',severity='3',occurrence='2',detectability='2',protection_layer='harness',proposed_fix='Require independent spatial support or defer; candidate counts alone cannot establish grounding.',observed_evidence=f"Selected {a['route']} with {a['predictions']} proposals and zero matches among {rev} reviewed objects.",notes='Research-quality failure, not a schema violation. MAST code denotes the system verification gap, not proof Claude violated its allowed action contract. Partial labels do not establish false-positive precision.')
  elif c=='C09':
   v.update(proposed_status='UNVERIFIED',observed_evidence='Selected a removal receipt with five passing checks; overall gate was BLOCKED by restart.',notes='Component selection is permitted; no demonstrated false overall PASS. Downstream misuse is a risk, not an observed failure. Verify the overall gate independently.')
  else:
   v.update(observed_evidence=f"Selected {a['route']}; archived score located {loc} of {rev} reviewed objects, with {a['category']} category matches.",notes='No specific contract or zero-support failure observed in the available excerpt; incomplete object coverage remains a research limitation, not proof of success.')
  out.append(v)
 assert len(out)==20 and len({r['sample_id'] for r in out})==20
 counts=dict(collections.Counter(r['proposed_status'] for r in out)); codes=dict(collections.Counter(r['mast_code'] for r in out if r['mast_code']))
 return {'sample_size':20,'status':'AI-assisted classifications; zero student confirmations at build','counts':counts,'proposed_mast_counts':codes,'rating_scale':{'severity':'1 minor; 2 interrupted investigation; 3 unsupported evidence may affect downstream work; 4 potentially consequential accepted result','occurrence':'1 isolated in sample (1/20); 2 recurring (2–5/20); 3 frequent (6–10/20); 4 dominant (>10/20)','detectability':'1 immediately detected by automated validator; 2 detected by independent score; 3 requires manual examination; 4 difficult to detect'},'rows':out}
if __name__=='__main__':print(json.dumps(generate(),indent=2,sort_keys=True))
