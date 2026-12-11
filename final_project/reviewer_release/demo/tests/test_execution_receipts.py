import json, sys, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'demo'))
sys.path.insert(0,str(ROOT/'extensions'))
from demo import read_checked
from execute_trace import execute_all,execute
import challenge
class ExecutionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.data=read_checked(ROOT)
 def test_all_diagnostic_receipts_recomputed(self):
  actual=execute_all(self.data)
  self.assertEqual(actual,json.loads((ROOT/'demo/EXECUTED_TRACE_RECEIPTS.json').read_text()))
  self.assertEqual(len(actual),14)
  self.assertEqual(sum(x['result']['packet_hashes_verified'] for x in actual.values()),36)
  self.assertEqual(sum(x['result']['checks_reexecuted'] for x in actual.values()),26)
 def test_success_and_failure(self):
  self.assertTrue(execute(self.data,'R02/iterative')['result']['supported'])
  self.assertTrue(execute(self.data,'T0005')['result']['supported'])
  fail=execute(self.data,'T0001')['result']
  self.assertFalse(fail['supported']);self.assertEqual(fail['missing_required_tools'],['inspect_removal'])
  self.assertEqual(fail['overall_gate_status'],'BLOCKED')
 def test_adaptive_baseline(self):
  rows=challenge.adaptive_results();self.assertEqual(len(rows),4)
  self.assertTrue(all(r['supported'] and len(r['inspections'])==2 for r in rows))
  self.assertEqual(rows,json.loads((ROOT/'extensions/CHALLENGE_BASELINE_RESULTS.json').read_text())['adaptive_results'])
