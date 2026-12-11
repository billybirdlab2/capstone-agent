import json,sys,unittest,copy,importlib.util
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'extensions'))
import challenge,make_audit
class RevisionTests(unittest.TestCase):
 def test_predeclared_audit(self):
  result=make_audit.generate();self.assertEqual(result,json.loads((ROOT/'extensions/AUDIT_AI_REVIEW.json').read_text()));self.assertEqual(result['counts'],{'FAILURE':5,'UNVERIFIED':3,'NO_OBSERVED_FAILURE':12});self.assertEqual(result['proposed_mast_counts'],{'1.1':1,'3.2':4})
 def test_baseline_execution(self):
  result=challenge.baseline_results();self.assertEqual(result,json.loads((ROOT/'extensions/CHALLENGE_BASELINE_RESULTS.json').read_text())['baseline_results']);self.assertEqual([sum(x['supported'] for x in result if x['policy']==k) for k in challenge.FIXED],[0,3,1])
 def test_identical_symptom_different_mechanism(self):
  self.assertEqual(len({str(c['continuity']) for c in challenge.INPUT['cases'].values()}),1);self.assertEqual(len({x['diagnosis'] for x in challenge.REFERENCE['cases'].values()}),4)
 def test_menu_invariance(self):
  for c in challenge.INPUT['cases']:
   for seen in ({},{'native':challenge.INPUT['cases'][c]['native']}):
    p=challenge.packet(c,seen,'original');q=challenge.packet(c,seen,'reversed');self.assertEqual([a['decision'] for a in p['choices']],list(reversed([a['decision'] for a in q['choices']])));self.assertNotIn('reference',p);self.assertNotIn('required',p);self.assertEqual(p['observed'],seen)
 def test_required_evidence(self):
  for c,ref in challenge.REFERENCE['cases'].items():
   f={'target':ref['diagnosis'],'next_check':ref['next_check']};self.assertFalse(challenge.score(c,{},f)['supported']);seen={k:challenge.INPUT['cases'][c][k] for k in ref['required']};self.assertTrue(challenge.score(c,seen,f)['supported']);self.assertFalse(challenge.score(c,seen,dict(f,next_check='unknown'))['supported'])
 def test_bounded_mock_and_invariance(self):
  # A test double checks control flow only; it is not a model performance experiment.
  for case,ref in challenge.REFERENCE['cases'].items():
   for v in ('original','reversed'):
    log=[];wanted=[{'action':'inspect','target':k} for k in ref['required']]+[{'action':'finish','target':ref['diagnosis'],'next_check':ref['next_check']}]
    def mock(p):
     a=wanted.pop(0);return next(i['id'] for i in p['choices'] if i['decision']==a),{'mock':True,'model':challenge.MODEL,'exit_code':0,'usage':{},'response_length_exceeded':False,'observed_stdout_sha256':'0'*64,'latency_s':0}
    r=challenge.run_trial(case,v,mock,log.append);self.assertTrue(r['supported']);self.assertEqual(len(r['inspections']),2);self.assertEqual(len([e for e in log if e['event']=='request']),3)
 def test_bad_menu_stops(self):
  log=[];r=challenge.run_trial('D01','original',lambda p:(-1,{'mock':True,'model':challenge.MODEL,'exit_code':0,'usage':{},'response_length_exceeded':False,'observed_stdout_sha256':'0'*64,'latency_s':0}),log.append);self.assertFalse(r['supported']);self.assertEqual(r['status'],'invalid_or_failed_decision');self.assertEqual(len(log),2)
