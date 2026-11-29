"""Statistical, privacy, tamper-checking and non-overwriting offline export tests."""
import csv
import io
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

import campaign
import plan
import policy
import reporting as r


class ReportingTests(unittest.TestCase):
    def test_wilson_and_unknown_cost(self):
        self.assertEqual(r.wilson(0,0),(None,None))
        lo,hi=r.wilson(3,4)
        self.assertAlmostEqual(lo,0.30064184)
        self.assertAlmostEqual(hi,0.95441274)
        self.assertAlmostEqual(r.wilson(0,4)[0],0)
        events=[{"event":"reserve"},{"event":"complete","receipt":{"usage":{"cost_usd":.25}}},{"event":"reserve"}]
        metrics=r.ledger_metrics(events)
        self.assertEqual(metrics["reported_cost_usd"],.25)
        self.assertEqual(metrics["model_calls_unknown"],1)
        self.assertEqual(metrics["cost_coverage"],.5)
        self.assertIsNone(metrics["reported_input_tokens"])
        self.assertIsNone(r.ledger_metrics([{"event":"reserve"}])["reported_cost_usd"])

    def test_private_and_extra_members_rejected(self):
        with self.assertRaises(ValueError):
            r._privacy_check({"private.txt":b"x"})
        with self.assertRaises(ValueError):
            r._privacy_check({"OVERNIGHT_SUMMARY.md":b"/Users/private/review.json","VERIFICATION.json":b"{}"})

    def test_statistics_missing_matched_slots(self):
        def row(slot,case,arm,done,success):
            return dict(slot_id=slot,case_id=case,cohort="real",block=slot[:-1],arm=arm,verified=done,supported_success=success)
        rows=[row(f"{b}{a}",f"R0{b}",a,a!="D" or b==1,True if a=="B" or (a=="D" and b==1) else False)
              for b in (1,2) for a in "ABCD"]
        fixed=[row(f"F-{b}",f"R0{b}","F",True,True) for b in (1,2)]
        output=[x for x in r.paired(rows,fixed) if x["case_id"] is None]
        ba=next(x for x in output if x["contrast"]=="B-A")
        df=next(x for x in output if x["contrast"]=="D-F")
        self.assertEqual(ba["wins"],2)
        self.assertEqual(ba["equal_case_paired_difference"],1)
        self.assertEqual(df["ties"],1)
        self.assertEqual(df["missing_pairs"],1)
        self.assertEqual(df["paired_mean_difference"],0)
        self.assertEqual(df["strict_scheduled_mean_difference"],-.5)

    def test_technical_failure_cannot_earn_synthetic_abstention(self):
        slot=dict(slot_id="T01",case_id="S01",group="G",block=1,repeat=1,arm="C",cohort="synthetic")
        ref=dict(acceptable_answers=["needs_human"],required_tools=["inspect_restart","inspect_removal"])
        events=[{"event":"feedback","tool":t,"observation":{"status":"available"}} for t in ref["required_tools"]]
        f=dict(diagnosis=None,final_disposition="NEEDS_HUMAN",authority="harness",failure_category=None,
               valid_model_decisions=2,inspections=2,elapsed_s=0,evidence_digest="0"*64)
        self.assertTrue(r.score(slot,"mock",f,events,ref,[])["supported_success"])
        self.assertFalse(r.score(slot,"mock",f,events[:1],ref,[])["supported_success"])
        f["failure_category"]="DECISION_INVALID_JSON"
        res=r.score(slot,"mock",f,events,ref,[])
        self.assertFalse(res["appropriate_abstention"])
        self.assertFalse(res["supported_success"])
        self.assertEqual(res["invalid_json"],1)

    def test_partial_zip_replay_and_blocked_checksum(self):
        kit=Path(os.environ.get("ME295_KIT", Path.home()/"Downloads"/"ME295_Lab4_Course_Kit_v2_1")).resolve()
        with tempfile.TemporaryDirectory() as td:
            run=Path(td)/"run"
            dest=Path(td)/"return"
            p,slots,cases=plan.prepare_mock(run,kit,profile="reduced")
            dr=plan.dr_for(run)
            campaign.baselines(run,cases)
            a=campaign.auth(run,p,272,6,10,"qualification")
            worker=campaign.make_worker(run,p,a,272)
            for s in slots[:4]:
                c=cases[s["case_id"]]
                policy.execute_trial(run/"trials"/s["slot_id"],s,c,plan.case_data(run,c),dr,campaign.digest_protocol(run),
                                     lambda packet:worker.call(s["slot_id"],packet),mode="mock")
            p1=r.collect(run,downloads=dest)
            counts=r.check_archive(p1)
            self.assertEqual((counts["status"],counts["scheduled"],counts["verified"],counts["baselines_verified"]),
                             ("PARTIAL",108,4,17))
            with zipfile.ZipFile(p1) as z:
                self.assertEqual(set(z.namelist()),r.BUNDLE|{"SHA256SUMS.txt"})
                self.assertNotIn("http",z.read("REPORT.html").decode().lower())
                trials=list(csv.DictReader(io.StringIO(z.read("TRIAL_RESULTS.csv").decode())))
                self.assertEqual(len(trials),108)
                self.assertEqual(sum(x["execution_status"]=="NOT_RUN" for x in trials),104)
                self.assertIn("MOCK REHEARSAL",z.read("OVERNIGHT_SUMMARY.md").decode())
            # Alter the bytes under a valid filename. check_archive must reject changed contents.
            with zipfile.ZipFile(p1) as src, zipfile.ZipFile(dest/"changed.zip","x") as target:
                for name in src.namelist():
                    target.writestr(name,src.read(name)+(b"x" if name=="READINESS.md" else b""))
            with self.assertRaises(ValueError):
                r.check_archive(dest/"changed.zip")
            # A changed producer summary leaves the slot listed and blocks its verification.
            (run/"trials"/slots[0]["slot_id"]/"final.json").write_bytes(b"{}")
            p2=r.collect(run,downloads=dest)
            self.assertNotEqual(p1,p2)
            self.assertEqual(r.check_archive(p2)["integrity_failures"],1)
            self.assertEqual(r.check_archive(p1)["verified"],4)
            (run/"ledger.jsonl").write_text("invalid-record\n")
            blocked=r.check_archive(r.collect(run,downloads=dest))
            self.assertEqual(blocked["status"],"BLOCKED")
            self.assertIsNone(blocked["scheduled"])


if __name__=="__main__":
    unittest.main()
