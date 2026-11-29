"""Offline ablation checks. The subprocess-level transport test uses a temporary fake CLI."""
import copy
import itertools
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import build_controls as controls
import plan
import policy


class PolicyContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kit = Path(os.environ.get("ME295_COURSE_KIT", Path.home()/"Downloads"/"ME295_Lab4_Course_Kit_v2_1")).resolve()
        cls.rc, cls.dr = plan.original_modules(cls.kit)
        cls.fixtures = controls.synthetic_cases()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()

    def simulate(self, case, data, arm, callback=None, cohort="synthetic"):
        root = self.base / (arm + "-" + case["id"] + "-" + str(len(list(self.base.iterdir()))))
        slot = {"case_id": case["id"], "cohort": cohort, "arm": arm, "slot_id": root.name}
        seq = itertools.count(1)
        def call(p):
            value, receipt = (callback or policy.mock_call)(p)
            return value, receipt, next(seq)
        mode = "fixed" if arm == "F" else "mock"
        fn = None if arm == "F" else call
        args = root, slot, case, data, self.dr, "a" * 64
        written = policy.execute_trial(*args, call=fn, mode=mode)
        final, events = policy.verify_trial(*args, mode=mode)
        self.assertEqual(written, final)
        return final, events, args, mode

    def test_historical_A_packets_and_B_object_order_every_case(self):
        for c, data, _ in self.fixtures:
            obs = {}
            for i in range(3):
                a = policy.encode_packet("A", c, data, obs, i, self.dr)
                control = self.dr.packet(c, data, dict(obs), 2-i, 3-i)
                self.assertEqual(policy.canonical(a), self.dr.canon(control))
                b = policy.encode_packet("B", c, data, obs, i, self.dr)
                self.assertEqual([x["decision"] for x in b["choices"]], a["choices"])
                self.assertEqual(set(a) - {"system", "choices"}, set(b) - {"system", "choices"})
                for k in set(a) - {"system", "choices"}:
                    self.assertEqual(a[k], b[k])
                self.assertNotIn("EXACT object", b["system"])
                if i < 2:
                    t = policy.required_tools(c["kind"])[i]
                    obs[t] = self.dr.dispatch(data, t)

    def test_indexes_types_round_trip_stale_menus_and_repeated_inspection(self):
        c, data, _ = self.fixtures[0]
        p = policy.encode_packet("D", c, data, {}, 0, self.dr)
        seal = policy.digest(p)
        for item in p["choices"]:
            self.assertEqual(policy.decode("D", p, item["id"], seal), (item["decision"], item["id"]))
        for bad in (True, False, "1", 0.0, -1, len(p["choices"]), {"id": 1}, None, [], "explanation"):
            self.assertEqual(policy.decode("D", p, bad, seal), (None, None))
        t = policy.required_tools(c["kind"])[0]
        new = policy.encode_packet("D", c, data, {t: self.dr.dispatch(data,t)}, 1, self.dr)
        with self.assertRaisesRegex(ValueError, "Stale"):
            policy.decode("D", new, 1, seal)
        self.assertNotIn(t, [a["decision"]["target"] for a in new["choices"]])
        self.assertNotEqual(new["choices"][1], p["choices"][1])

    def test_all_controls_fixed_and_hybrid_known_outcomes(self):
        for c, data, oracle in self.fixtures:
            for arm in ("C", "D", "F"):
                with self.subTest(c=c["id"], arm=arm):
                    res, events, _, _ = self.simulate(c, data, arm)
                    self.assertIn(res["diagnosis"] or "needs_human", oracle["acceptable_answers"])
                    self.assertEqual(res["inspections"], 2)
                    self.assertEqual(res["attempted_model_calls"], 0 if arm == "F" else 2)
                    self.assertEqual(events[-1]["authority"], "checklist" if arm=="F" else "harness")
                    self.assertEqual(res["failure_category"], None)
                    if oracle["fixture_id"] == "S12" and arm == "F":
                        self.assertNotEqual(res["original_checklist_diagnosis"], res["diagnosis"])

    def test_historical_control_replays_model_after_two_inspections(self):
        for arm in ("A", "B"):
            c, data, _ = self.fixtures[2]
            final, events, _, _ = self.simulate(c, data, arm)
            self.assertEqual(final["attempted_model_calls"], 3)
            requests = [e for e in events if e["event"] == "model_request"]
            self.assertEqual([len(e["packet"]["observations"]) for e in requests], [0, 1, 2])

    def test_explicit_model_abstention_is_respected(self):
        c, data, _ = self.fixtures[0]
        for arm in "ABCD":
            def abstain(p):
                decision = 0 if arm in ("B", "D") else dict(policy.ABSTAIN)
                _, receipt = policy.mock_call(p)
                receipt["observed_stdout_sha256"] = policy.digest(decision)
                return decision, receipt
            result = self.simulate(c, data, arm, abstain)[0]
            self.assertEqual((result["inspections"], result["authority"], result["failure_category"]), (0, "model", None))
            self.assertEqual(result["final_disposition"], "NEEDS_HUMAN")

    def test_inspecting_probe_steps_cannot_rescue_hybrid(self):
        c, data, _ = next(x for x in self.fixtures if x[2]["fixture_id"]=="S09")
        def waste(p):
            actions = [e["decision"] for e in p["choices"]]
            target = "inspect_probe_steps" if not p["observations"] else "inspect_removal"
            answer = next(i for i,a in enumerate(actions) if a["target"] == target)
            _, rec = policy.mock_call(p)
            rec["observed_stdout_sha256"] = policy.digest(answer)
            return answer, rec
        result = self.simulate(c, data, "D", waste)[0]
        self.assertIsNone(result["diagnosis"])
        self.assertEqual(result["overall_gate_status"], "BLOCKED")
        self.assertEqual(result["observed_tools"], ["inspect_probe_steps", "inspect_removal"])

    def test_visibility_only_permutation_missing_and_contradictory_evidence(self):
        for fixture, kind in ((1, "saved_window"), (5, "technical_window")):
            data = controls.fixture(fixture, "unit")
            if kind == "technical_window":
                for lane in data["lanes"].values():
                    lane[1]["active"] = 0
            self.rc.validate_data(data)
            a,b = policy.required_tools(kind)
            obs = {a:self.dr.dispatch(data,a), b:self.dr.dispatch(data,b)}
            self.assertIsNone(policy.evidence_decision(kind,{a:obs[a]}))
            target = policy.evidence_decision(kind,obs)["target"]
            self.assertEqual(target, "route_A_only" if kind=="saved_window" else "visibility_only")
            if kind == "saved_window":
                self.assertEqual(policy.evidence_decision(kind,{b:obs[a],a:obs[b]})["target"],"route_B_only")
            corrupted = copy.deepcopy(obs)
            corrupted[b]["frames"][1]["frame_sha256"] = "0"*64
            self.assertEqual(policy.evidence_decision(kind,corrupted),policy.ABSTAIN)
            corrupted = copy.deepcopy(obs)
            corrupted[b]["off_prompt_with_visible"] += 1
            self.assertEqual(policy.evidence_decision(kind,corrupted),policy.ABSTAIN)
        data = controls.fixture(9, "unit")
        a,b = policy.required_tools("qualification")
        obs = {t:self.dr.dispatch(data,t) for t in (a,b)}
        self.assertIsNone(policy.evidence_decision("qualification",{b:obs[b]}))
        obs[a]["reason"] = "unreported"
        self.assertEqual(policy.evidence_decision("qualification",obs),policy.ABSTAIN)
        obs[b]["measurements"] = []
        self.assertEqual(policy.evidence_decision("qualification",obs),policy.ABSTAIN)

    def test_quarantines_model_and_provider_failures_and_never_logs_raw(self):
        c,data,_ = self.fixtures[0]
        for err in ("INVALID_MENU", "DECISION_INVALID_JSON", "CLI_TIMEOUT","AUTH_REQUIRED"):
            def fail(p):
                if err=="INVALID_MENU":
                    _, rec = policy.mock_call(p)
                    return {"inj":"PRIVATE_MARKER"}, rec
                return None, {"mock":True, "error":"adapter_exit_or_response_limit","adapter_error":err}
            final,ev,args,_ = self.simulate(c,data,"B",fail)
            self.assertEqual(final["failure_category"],err)
            self.assertEqual(final["valid_model_decisions"],0)
            self.assertEqual(final["inspections"],0)
            self.assertNotIn(b"PRIVATE_MARKER",(args[0]/"steps.jsonl").read_bytes())
        with self.assertRaises(ValueError):
            policy.safe_receipt({"error":"model_timeout","latency_s":1,"usage":{"cost_usd":0}})
        with self.assertRaises(ValueError):
            policy.safe_receipt({"error":"raw provider text"})
        with self.assertRaises(ValueError):
            policy.safe_receipt({"error":"model_timeout","raw_stderr":"private"})

    def test_replay_rejects_changed_source_evidence_even_if_trace_resealed(self):
        c,data,_ = self.fixtures[0]
        _,events,args,mode = self.simulate(c,data,"D")
        obs = next(e for e in events if e["event"]=="feedback")
        obs["observation"]["scope"] = "forged"
        obs["observation_sha256"] = policy.digest(obs["observation"])
        for i,e in enumerate(events):
            e["previous"] = events[i-1]["digest"] if i else "0"*64
            e["digest"] = policy.digest({k:v for k,v in e.items() if k!="digest"})
        p=args[0]/"steps.jsonl"
        p.write_bytes(b"".join(policy.canonical(e)+b"\n" for e in events))
        sp=args[0]/"seal.json"
        seal=json.loads(sp.read_bytes())
        seal["steps_sha256"]=policy.sha(p.read_bytes())
        sp.write_bytes(policy.canonical(seal))
        with self.assertRaisesRegex(ValueError,"frozen source"):
            policy.verify_trial(*args,mode=mode)

    def test_replay_independently_rejects_faulty_hybrid_and_synthetic_checklist_math(self):
        c, data, _ = next(x for x in self.fixtures if x[2]["fixture_id"] == "S01")
        correct_rule = policy.evidence_decision
        def wrong(kind, observed):
            proper = correct_rule(kind, observed)
            if proper is None:
                return None
            return {"action":"select_diagnosis", "target":"route_B_only", "reason":"observed_support"}
        for arm in ("C", "F"):
            with mock.patch.object(policy, "evidence_decision", side_effect=wrong):
                with self.assertRaisesRegex(ValueError, "Decision replay differs"):
                    self.simulate(c, data, arm)

    def test_packet_schema_blocked_before_call(self):
        c,data,_ = self.fixtures[0]
        dirty = dict(data, secret="PRIVATE_MARKER")
        with self.assertRaises(ValueError):
            self.simulate(c,dirty,"B",callback=lambda p: self.fail("model called on invalid data"))

    def test_original_adapter_objects_and_integer_end_to_end_offline(self):
        runner,lock = policy.qualified_transport(self.kit)
        self.assertEqual(lock["model"],policy.MODEL)
        # Only this synthetic executable can service a Claude request in the temporary subprocess PATH.
        binary=self.base/"claude"
        binary.write_text("""#!/usr/bin/env python3
import json,sys
assert sys.argv[1:14] == ['-p','--output-format','json','--tools','','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--no-session-persistence','--disallowedTools','*','--max-turns','1']
assert sys.argv[14:18] == ['--safe-mode','--model','claude-opus-5-5','--system-prompt']
p=json.load(sys.stdin)
first=p['choices'][0]
result=first['id'] if 'id' in first else {k:first[k] for k in ('target','reason','action')}
print(json.dumps(dict(subtype='success',is_error=False,num_turns=1,modelUsage={'claude-opus-5-5':{}},usage={'input_tokens':1,'output_tokens':2},total_cost_usd=0,result=json.dumps(result))))
""")
        binary.chmod(0o700)
        with mock.patch.dict(os.environ, {"PATH":str(self.base)+os.pathsep+os.environ["PATH"]}):
            self.assertEqual(Path(policy.shutil.which("claude")),binary)
            for packet,expect in policy.probe_packets():
                answer,receipt=runner.model_turn(lock,packet)
                self.assertTrue(policy.same(answer,expect),receipt)
                policy.safe_receipt(receipt)
                self.assertTrue(policy._response_binding(answer,receipt,"fresh"))
                self.assertFalse(policy._response_binding(-1234,receipt,"fresh"))

    def test_pinned_adapter_parser_rejects_invalid_json(self):
        import importlib.util
        path=self.kit / plan.V12 / "engine" / "claude_adapter.py"
        spec=importlib.util.spec_from_file_location("overnight_verified_adapter",path)
        mod=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.parse_decision("0"),0)
        with self.assertRaisesRegex(ValueError,"DECISION_INVALID_JSON"):
            mod.parse_decision("Return 0")
