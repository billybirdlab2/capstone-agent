import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("operator_workflow",ROOT/"lab4.py")
w=importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)

class OperatorWorkflow(unittest.TestCase):
    def test_bounded_fresh_primary(self):
        self.assertEqual(sum(w.CAPS.values()),143)
        self.assertEqual(sum(v for k,v in w.COUNTS.items() if k in w.CAPS),55)
        self.assertEqual(sum(v for k,v in w.COUNTS.items() if k not in w.CAPS),87)
        self.assertEqual(w.parser().parse_args(["smoke"]).max_model_calls,0)

    def test_status_separates_valid_escalation_from_failed_decision(self):
        with tempfile.TemporaryDirectory() as d:
            work=Path(d)
            (work/"study-plan.json").write_text(json.dumps({"schedule":{"smoke":[["C03","iterative"]]}}))
            stage=work/"runs/smoke/001"
            stage.mkdir(parents=True)
            self.assertEqual(w.stage_state(work,"smoke")[0],"INCOMPLETE_OR_FAILED")
            (stage/"seal.json").write_text("{}")
            lock=work/"experiment.lock.json"
            lock.write_text("{}")
            final={"case_id":"C03","policy":"iterative","mode":"fresh","model_calls":1,"valid_model_decisions":1,"protocol_sha256":w.digest(lock)}
            with mock.patch.object(w,"qualified_runner") as runner:
                runner.return_value.audit.return_value=(final,[{"event":"decision","valid":True}])
                self.assertEqual(w.stage_state(work,"smoke"),("COMPLETE",1,1))
                runner.return_value.audit.return_value=(final,[{"event":"decision","valid":False}])
                with mock.patch.object(w,"run") as invoke, self.assertRaises(ValueError):
                    w.stage_run(work,"smoke")
                invoke.assert_not_called()

    def test_preexisting_stage_reuse(self):
        with mock.patch.object(w,"stage_state",return_value=("COMPLETE",1,1)), mock.patch.object(w,"run") as call:
            with contextlib.redirect_stdout(io.StringIO()):
                w.stage_run(Path("existing"),"smoke")
            call.assert_not_called()

    def test_rejected_spend_does_not_invoke_adapter(self):
        args=SimpleNamespace(cmd="smoke",state=Path("."),allow_fresh=True,max_model_calls=2)
        with mock.patch.object(w,"verify_kit"), mock.patch.object(w,"get_config",return_value=({},Path("."))), \
             mock.patch.object(w,"validate_work",return_value={}),mock.patch.object(w,"stage_state",return_value=("NOT_STARTED",0,0)), \
             mock.patch.object(w,"stage_run") as paid,contextlib.redirect_stdout(io.StringIO()),self.assertRaises(ValueError):
            w.paid(args)
        paid.assert_not_called()

    def test_no_intentional_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"receipt.json"
            w.save(p,{"first":1})
            with self.assertRaises(FileExistsError):
                w.save(p,{"second":2})
            self.assertEqual(w.read(p),{"first":1})

if __name__=="__main__":
    unittest.main()
