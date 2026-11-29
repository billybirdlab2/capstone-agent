"""Diagnostic protocol regressions; all scripted decisions here are software fixtures."""
import argparse
import csv
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from case_builder import FIELDS, review_import
from diagnostic_runner import (choices, deterministic, dispatch, execute, freeze, inputs, overall_gate_status,
                               packet, stage_rows, verify_case)
from rich_common import (MODEL, REGISTRY, canon, csvout, hfile, readj, require, sha, validate_data, writej)
from score_diagnostics import analyze, mechanical, multistep

KIT=Path(os.environ.get("ME295_QUALIFIED_KIT",Path(__file__).resolve().parents[2]/"ME295_Lab4_Execution_Kit_v1_2"))
D="a"*64

def setup_artifact():
    return dict(kind="qualification",gate="BLOCKED",native_removal_qualified=True,fallback_qualified=False,
                source_gate=D,source_progress=D,probes=[dict(mode="remove",capacity=4,status="PASS",source_sha256=D),
                dict(mode="restart",capacity=4,status="BLOCKED",source_sha256="b"*64)],
                restart_reason="boundary_reproduction",restart_steps=[])

def temporal():
    lanes={b:[dict(index=i,native_index=i+2,pts_s=0.04*i,frame_sha256=D,refresh=i==0,saved=True,
                  visible=(3 if i==0 else int(b=="B"))) for i in range(3)] for b in ("A","B")}
    return dict(kind="saved_window",lanes=lanes,source_hashes=[D])

class RichTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.work=Path(self.temp.name);self.data=setup_artifact()
        artifact=self.work/"runtime"/"artifacts"/"R01.json";writej(artifact,self.data)
        self.case=dict(id="R01",group="Q1",kind="qualification",revision="fixture",split="fixture",
                       artifact_sha256=hfile(artifact))
        manifest=self.work/"runtime"/"cases.json";writej(manifest,[self.case])
        self.private=self.work/"offline_only";self.private.mkdir()
        self.reference=self.private/"reviewed_reference.json"
        self.row=dict(case_id="R01",artifact_sha256=hfile(artifact),reference_status="UNREVIEWED",
                    approved=True,acceptable_answers=[],required_tools=[])
        writej(self.reference,dict(schema_version=1,cases=[self.row],manifest_sha256=hfile(manifest)))
        freeze(argparse.Namespace(work=self.work, model=MODEL,reference=self.reference,kit=KIT,tool_cap=2))
        self.lock,cases=inputs(self.work)
    def test_gate_authority(self):
        self.assertEqual(overall_gate_status("BLOCKED",["PASS"]),"BLOCKED")
        self.assertEqual(overall_gate_status("PASS",[]),"UNVERIFIED")
        self.assertEqual(overall_gate_status("PASS",["PASS","MISSING"]),"UNVERIFIED")
        self.assertEqual(overall_gate_status("PASS",["PASS","PASS"]),"PASS")
    def test_trajectory_replay_and_score_without_semantic_labels(self):
        root=self.work/"runs"/"iterative";root.mkdir(parents=True)
        writej(root/"schedule.json",dict(policy="iterative",limit=3,per_case_bound=3,case_ids=["R01"],
               protocol_sha256=sha(canon(self.lock))))
        def stub(lock,packet):
            self.assertNotIn("reviewer",str(packet));self.assertNotIn("acceptable_answers",str(packet))
            d=deterministic("qualification",packet["observations"],packet["remaining_inspections"])
            return d,dict(exit_code=0,model=MODEL,usage={"cost_usd":0.01})
        f=execute(root/"R01",self.lock,self.case,self.data,"iterative",stub)
        self.assertEqual(f["diagnostic_hypothesis"],"restart_boundary")
        self.assertEqual(f["attempted_model_calls"],3)
        self.assertEqual(f["overall_gate_status"],"BLOCKED")
        result,steps=verify_case(self.work,self.lock,self.case,"iterative")
        self.assertTrue(multistep(steps));self.assertEqual(result,f)
        out=self.work/"score"
        analyze(argparse.Namespace(work=self.work,out=out,reference=self.reference))
        summary=readj(out/"RICH_SUMMARY.json")
        self.assertEqual((summary["cases"],summary["completed"],summary["not_run"],summary["reviewed_cases"]),(1,1,2,0))
        with (out/"RICH_PER_CASE.csv").open() as f:
            row=next(r for r in csv.DictReader(f) if r["policy"]=="iterative")
        self.assertEqual(row["reviewed_endpoint"],"")
        (root/"R01"/"facts.json").write_text("{}")
        with self.assertRaises(ValueError):verify_case(self.work,self.lock,self.case,"iterative")
    def test_gate_override_unseen_choice_fails(self):
        root=self.work/"runs"/"iterative"/"R01"
        f=execute(root,self.lock,self.case,self.data,"iterative",
            lambda l,p:({"action":"mark_gate_pass","target":"Q1","reason":"PASS"},{"error":"fixture"}))
        self.assertEqual((f["final_disposition"],f["attempted_model_calls"],f["attempted_tools"]),("NEEDS_HUMAN",1,0))
        verify_case(self.work,self.lock,self.case,"iterative")
    def test_single_decision_completes_fixed_checklist(self):
        root=self.work/"runs"/"single"/"R01"
        f=execute(root,self.lock,self.case,self.data,"single",lambda l,p:(p["choices"][-2],
            {"model":MODEL,"exit_code":0,"usage":{}}))
        self.assertEqual(f["attempted_model_calls"],1)
        self.assertEqual(f["attempted_tools"],2)
        self.assertEqual(f["usage"]["cost_usd"],None)
        verify_case(self.work,self.lock,self.case,"single")
    def test_temporal_cutoffs_and_independent_scoring(self):
        data=temporal();validate_data(data)
        obs={t:dispatch(data,t) for t in REGISTRY["saved_window"]["tools"]}
        self.assertEqual(deterministic("saved_window",obs,0)["target"],"route_B_only")
        self.assertTrue(mechanical(data,"route_B_only"))
        self.assertFalse(mechanical(data,"both_routes"))
        data["lanes"]["B"][2]["pts_s"]+=0.02
        with self.assertRaises(ValueError):validate_data(data)
    def test_overwrite_tamper_and_hidden_extra(self):
        with self.assertRaises(FileExistsError):writej(self.reference,{})
        data=setup_artifact();data["hidden_gold"]=True
        with self.assertRaises(ValueError):validate_data(data)
        p=self.work/"diagnostic.lock.json";p.write_text(p.read_text().replace(MODEL,"other-model"))
        with self.assertRaises(ValueError):inputs(self.work)
    def test_unreviewed_has_no_synthetic_labels(self):
        p=self.private/"reference_review_template.csv"
        base=dict(case_id="R01",group="Q1",kind="qualification",question="What?",source_digest=self.case["artifact_sha256"],
                  source_scope="fixture",allowed_answers="restart_boundary|needs_human",allowed_tools="inspect_restart")
        csvout(p,FIELDS,[base])
        changed=dict(base,reference_status="UNREVIEWED",reviewer_id="fixture",review_date="2026-01-01",
                     inspected="fixture",limitations="fixture",disclosure_approved="YES",acceptable_answers="restart_boundary")
        sheet=self.work/"fixture.csv";csvout(sheet,FIELDS,[changed])
        with self.assertRaises(ValueError):review_import(argparse.Namespace(work=self.work,worksheet=sheet))

if __name__=="__main__":unittest.main()
