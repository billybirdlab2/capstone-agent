import argparse
import contextlib
import csv
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
source=importlib.util.spec_from_file_location("operator_interruption",ROOT/"lab4.py")
w=importlib.util.module_from_spec(source)
source.loader.exec_module(w)


class InterruptedWorkflow(unittest.TestCase):
    def test_torn_final_is_quarantined_without_rewriting_original(self):
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp)/"study"
            snapshot=Path(temp)/"returned"
            snapshot.mkdir()
            (work/"runtime/artifacts").mkdir(parents=True)
            (work/"offline_only").mkdir()
            src=work/"runtime/artifacts/C03.json"
            src.write_text("{}")
            cases={"cases":[{"routes":{"native":{"file":"artifacts/C03.json","sha256":w.digest(src)}}}]}
            (work/"runtime/cases.json").write_text(json.dumps(cases))
            for name in ("experiment.lock.json","study-seal.json","offline_only/archived_counts.json"):
                (work/name).write_text("{}")
            (work/"study-plan.json").write_text(json.dumps({"schedule":{"smoke":[["C03","iterative"]]}}))
            self.assertEqual(w.reporting_work(work,snapshot),work)
            torn=work/"runs/smoke/001"
            torn.mkdir(parents=True)
            (torn/"final.json").write_bytes(b'{"sensitive_test_marker":')
            with contextlib.redirect_stdout(io.StringIO()):
                projected=w.reporting_work(work,snapshot)
            self.assertEqual((torn/"final.json").read_bytes(),b'{"sensitive_test_marker":')
            self.assertTrue((projected/"runs/smoke/001").is_dir())
            self.assertFalse((projected/"runs/smoke/001/final.json").exists())
            self.assertEqual(w.digest(projected/"study-plan.json"),w.digest(work/"study-plan.json"))
            self.assertEqual(w.digest(projected/"runtime/artifacts/C03.json"),w.digest(src))

    def test_collection_filters_unsealed_private_output(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            partial=root/"runs/smoke/001"
            partial.mkdir(parents=True)
            (partial/"steps.jsonl").write_bytes(b'{"sensitive_test_marker":')
            (root/"TRACE_INDEX.csv").write_text("stage,trial,case,status\nsmoke,1,C03,INCOMPLETE_OR_ERROR\n")
            outputs=w.compact_receipts(root,root,root)
            data=outputs["FAILED_MODEL_TURNS.json"].read_text()
            self.assertEqual(json.loads(data)[0]["category"],"INCOMPLETE_OR_ERROR")
            self.assertNotIn("sensitive_test_marker",data)
            self.assertEqual(json.loads(outputs["INTEGRATED_TRACE.json"].read_text())["status"],"NO_VERIFIED_FRESH_FEEDBACK")

    def test_bad_existing_seal_is_an_integrity_error(self):
        with tempfile.TemporaryDirectory() as temp:
            work=Path(temp)
            (work/"study-plan.json").write_text(json.dumps({"schedule":{"smoke":[["C03","iterative"]]}}))
            stage=work/"runs/smoke/001"
            stage.mkdir(parents=True)
            (stage/"seal.json").write_text("{}")
            with self.assertRaises(ValueError):
                w.stage_state(work,"smoke")

    def test_older_compatible_looking_schedule_kept_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            old=base/"study-older"
            old.mkdir()
            (old/"study-plan.json").write_text("{}")
            (old/"experiment.lock.json").write_text(json.dumps(dict(code_sha256="earlier",adapter_sha256="earlier")))
            args=argparse.Namespace(work=None,state=base/"session")
            with mock.patch.object(w,"expected",return_value=True),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(w.find_work(args),args.state/"study")

if __name__=="__main__":
    unittest.main()
