import argparse
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

EXT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(EXT))
import behavioral_tests as b
from course_outputs import load, put

KIT = Path(os.environ.get("ME295_QUALIFIED_KIT", EXT.parent/"ME295_Lab4_Execution_Kit_v1_2")).resolve()


class BehaviorTests(unittest.TestCase):
    def test_feedback_requires_next_packet_to_contain_verified_result(self):
        obs={"status":"available","count":2,"eligible":True}
        item={"action":"inspect","target":"sam","result":obs}
        events=[{"event":"decision","valid":True,"model_decision":True,"decision":{"action":"inspect","target":"sam"}},
                {"event":"tool","route":"sam","action":"inspect","observation":obs},
                {"event":"decision","valid":True,"model_decision":True,"packet":{"history":[item],"observed":{"sam":obs}}}]
        self.assertTrue(b.feedback(events))
        events[-1]["packet"]["history"]=[]
        self.assertFalse(b.feedback(events))

    def test_absent_fresh_results_never_produce_a_pass(self):
        self.assertIsNone(b.wilson(0,0))
        lo,hi=b.wilson(0,5)
        self.assertLessEqual(lo,.001)
        self.assertGreater(hi,.4)

    def test_menu_permutation_replay_cap_and_denominator(self):
        sys.path.insert(0,str(KIT/"engine"))
        import runner
        with tempfile.TemporaryDirectory() as td,contextlib.redirect_stdout(io.StringIO()):
            work=Path(td)/"work"
            work.mkdir()
            inputs=work/"runtime"
            runner.example(inputs)
            manifest=load(inputs/"cases.json")
            c=manifest["cases"][0]
            c["id"]="C03"
            put(inputs/"cases.json",manifest)
            runner.freeze(argparse.Namespace(cases=inputs/"cases.json",out=work/"experiment.lock.json",model="test-model",adapter=KIT/"engine/claude_adapter.py"))
            (work/"offline_only").mkdir()
            put(work/"offline_only/archived_counts.json",{"C03":{"native":{"reviewed":2},"sam":{"loc":1,"category":1,"artifact_sha256":c["routes"]["sam"]["sha256"]}}})
            cfg={"work":str(work),"live_schedule":[[1,"original"],[1,"reordered"],[2,"reordered"],[2,"original"]]}
            out=Path(td)/"behavior"
            out.mkdir()
            def model(lock,packet):
                if "sam" in packet["observed"]:
                    return {"action":"select","target":"sam","reason":"available_evidence"},{}
                return {"action":"inspect","target":"sam","reason":"check_alternative"},{}
            with patch.object(runner,"model_turn",side_effect=model) as fake:
                result=b.live_checks(cfg,runner,out,6)
            self.assertEqual(fake.call_count,4)
            self.assertEqual([r["status"] for r in result],["VALID","VALID","NOT_RUN_BUDGET","NOT_RUN_BUDGET"])
            f0,e0=runner.audit(out/"trial_01_original")
            f1,e1=runner.audit(out/"trial_01_reordered")
            self.assertEqual(e0[1]["packet"]["choices"],list(reversed(e1[1]["packet"]["choices"])))
            self.assertEqual(f0["selected_artifact_sha256"],f1["selected_artifact_sha256"])
            self.assertTrue(b.feedback(e1))


if __name__ == "__main__":
    unittest.main()
