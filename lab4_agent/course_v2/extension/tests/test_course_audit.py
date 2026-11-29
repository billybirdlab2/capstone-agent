import argparse
import contextlib
import copy
import csv
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

EXT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(EXT))
import course_audit as audit
from protocol import canon, file_sha, load, sha, stamp, write_json


class TestSamplingAndReview(unittest.TestCase):
    def test_sample_blind_order_and_missing(self):
        rows=[dict(stage="reliability",trial=i,case="C03",policy="iterative") for i in range(1,26)]
        sample=audit.blinded_sample(rows,audit.SEED,20,"t",{})
        shuffled=audit.blinded_sample(list(reversed(rows)),audit.SEED,20,"t",{})
        self.assertEqual(sample,shuffled)
        self.assertEqual(len({r["trial"] for r in sample}),20)
        self.assertEqual(sample,sorted(sample,key=lambda r:r["trial"]))
        self.assertTrue(all(r["predeclared_status"]=="BEFORE_STAGE" for r in sample))
        fill=audit.blinded_sample(rows[:1]+[dict(stage="paired",trial=1,case="C03",policy="single")],audit.SEED,20,"t",{"reliability":True})
        self.assertEqual([r["predeclared_status"] for r in fill],["RETROSPECTIVE","BEFORE_STAGE"])

    def test_review_retains_missing_and_classifies_technical_cause_separately(self):
        empty=dict.fromkeys(audit.REVIEW_FIELDS,"")
        orig=[dict(empty,sample_id="S001",review_status="PENDING",trace_digest="a"*64),
              dict(empty,sample_id="S002",review_status="MISSING")]
        review=[dict(orig[0],review_status="INFRASTRUCTURE",reviewer="Owner",review_date="2026-11-28",
                     failure_event_id="E1",failure_family="TRANSPORT",observed_evidence="Receipt has an error",
                     proposed_fix="Check service availability",step_reference="1",severity="2",detectability="1",
                     protection_layer="external/infrastructure"),orig[1]]
        result,summary=audit.review_rows(orig,review)
        self.assertEqual((summary["sample_reviewed"],summary["reviewed_failure_traces"],summary["mast_failure_events"]),(1,1,0))
        self.assertEqual(result[0]["occurrence"],"1 (1/1 reviewed traces)")
        for new in ([review[0]],[dict(review[0],mast_code="3.1"),review[1]],
                    [dict(review[0],notes="/Users/private/file"),review[1]]):
            with self.assertRaises(ValueError):
                audit.review_rows(orig,new)

    def test_unknown_cost_and_no_interval(self):
        self.assertEqual(audit.wilson(0,0),(None,None))
        self.assertAlmostEqual(audit.wilson(25,25)[0],.8668,places=3)
        self.assertEqual(audit.ratio(0,0),None)


class TestTraceReconstruction(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        kit=Path(os.environ.get("ME295_QUALIFIED_KIT",str(EXT.parent/"ME295_Lab4_Execution_Kit_v1_2"))).expanduser()
        self.runner=audit.qualified_runner(kit)
        base=self.root/"runtime"
        (base/"artifacts").mkdir(parents=True)
        self.case=dict(id="C03",group="G01",split="dev",kind="spatial_summary",routes={})
        self.arts={}
        for route,count in [("native",0),("sam",0),("dino",4)]:
            art=dict(schema_version=1,kind="spatial_summary",route=route,case_id="C03",
                     source_sha256="b"*64,status="available",prediction_count=count)
            self.arts["C03",route]=art
            name="artifacts/"+route+".json"
            write_json(base/name,art)
            self.case["routes"][route]=dict(file=name,sha256=file_sha(base/name))
        self.lockpath=self.root/"experiment.lock.json"
        write_json(base/"cases.json",dict(schema_version=1,data_kind="research",cases=[self.case]))
        with contextlib.redirect_stdout(io.StringIO()):
            self.runner.freeze(argparse.Namespace(cases=base/"cases.json",out=self.lockpath,model=audit.MODEL,
                                                  adapter=kit/"engine"/"claude_adapter.py"))
        self.lock=load(self.lockpath)
        self.ident=dict(stage="smoke",trial=1,case="C03",policy="iterative")

    def run_trace(self,error=False):
        output=self.root/"test-origin"
        def local_fixture(lock,packet):
            if error:
                return None,dict(error="model_timeout",latency_s=.1)
            act,r,why=("inspect","dino","check_alternative") if not packet["history"] else ("select","dino","available_evidence")
            return dict(action=act,target=r,reason=why),dict(exit_code=0,response_length_exceeded=False,model=lock["model"],
                         observed_stdout_sha256="c"*64,usage=dict(input_tokens=29,output_tokens=5,cost_usd=.01))
        with mock.patch.object(self.runner,"model_turn",side_effect=local_fixture), contextlib.redirect_stdout(io.StringIO()):
            self.runner.run(argparse.Namespace(lock=self.lockpath,case="C03",policy="iterative",out=output,fresh=True))
        return output

    def check(self,path):
        return audit.analyze_trace(self.runner,path,self.ident,self.case,self.arts,self.lock,file_sha(self.lockpath))

    def test_model_tool_next_model_packet_on_fixture(self):
        final,errors,feedback,uses,excerpt=self.check(self.run_trace())
        self.assertTrue(feedback)
        self.assertFalse(errors)
        self.assertEqual([e["event"] for e in excerpt],["initial","decision","tool","decision"])
        self.assertEqual(excerpt[-1]["packet"]["history"][0]["result"]["count"],4)
        self.assertTrue(all("system" not in e.get("packet",{}) for e in excerpt))
        self.assertEqual(len(uses),2)
        self.assertEqual(final["selected_route"],"dino")

    def test_transport_failure_preserved(self):
        output=self.run_trace(error=True)
        f,errors,fb,uses,excerpt=self.check(output)
        row=dict(policy="iterative",reviewed=19)
        audit.score_row(row,f,errors,fb,{})
        self.assertFalse(fb)
        self.assertEqual(errors,["model_timeout"])
        self.assertEqual(row["status"],"SEALED_TECHNICAL_FAILURE")
        self.assertNotIn("loc",row)
        self.assertIsNone(uses[0]["cli_cost_usd"])

    def test_resealed_packet_with_legal_but_fabricated_observation_detected(self):
        output=self.run_trace()
        final,steps=self.runner.audit(output)
        steps[-1]["packet"]["history"][0]["result"]["count"]=999
        prev=None
        for e in steps:
            e["prev_sha256"]=prev
            e.pop("receipt_sha256")
            prev=sha(canon(e))
            e["receipt_sha256"]=prev
        (output/"steps.jsonl").write_bytes(b"".join(canon(e)+b"\n" for e in steps))
        final["receipt_tail"]=prev
        (output/"final.json").write_bytes(canon(final)+b"\n")
        seal=load(output/"seal.json")
        for name in seal["files"]:
            seal["files"][name]=file_sha(output/name)
        (output/"seal.json").write_bytes(canon(seal)+b"\n")
        self.runner.audit(output)
        with self.assertRaisesRegex(ValueError,"state/actions/history"):
            self.check(output)


if __name__=="__main__":
    unittest.main()
