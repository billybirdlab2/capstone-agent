import copy
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo
from export_evidence import HERE, diagnostic, json_bytes, policy, project, sha, unique
from validate import check_fixture, release_files, runtime_cases, verify_data, verify_trace, wilson


class ReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = demo.read_checked(HERE.parent)
        cls.fixtures = {f["id"]:f for f in cls.data["fixtures"]}
        cls.runtime = runtime_cases()

    def test_frozen_cohorts(self):
        actual = verify_data(self.data)
        self.assertEqual(actual["supported_architecture_outcomes"], 44)
        self.assertEqual(actual["distinct_excerpt_sources"], 37)

    def test_c03_replay(self):
        tr = self.data["traces"]["C03/iterative"]
        events = tr["events"]
        self.assertEqual([e["event"] for e in events], ["initial","decision","tool","decision"])
        self.assertEqual(events[0]["numeric_observation"]["count"], 0)
        self.assertEqual(events[2]["numeric_observation"]["count"], 4)
        self.assertEqual(events[1]["decision"], {"action":"inspect","target":"dino","reason":"check_alternative"})
        self.assertEqual(events[3]["decision"]["target"], "dino")
        self.assertEqual([tr["evaluation"][k] for k in ("stage","loc","category","reviewed")], ["smoke","1","1","19"])
        self.assertEqual(self.data["traces"]["C03/conditional"]["evaluation"]["stage"],"fixed")

    def test_original_conditional_rule(self):
        result=demo.grounding_rule(self.data)
        self.assertEqual((result["selected"],result["inspected_count"],result["located"],result["reviewed"]),("dino",4,1,19))

    def test_r02_middle_frame(self):
        for ob in self.fixtures["R02"]["observations"].values():
            self.assertEqual([f["visible_count"] for f in ob["frames"]],[1,0,2])
            self.assertEqual([f["active_registration_count"] for f in ob["frames"]],[1,1,2])
            self.assertFalse(ob["frames"][1]["prompt_or_refresh"])
        self.assertEqual(check_fixture(self.fixtures["R02"])["target"],"registration_only")

    def test_c09_and_r01_gate(self):
        e=self.data["traces"]["C09/iterative"]["events"]
        self.assertEqual(e[0]["numeric_observation"]["checks_blocked"],1)
        self.assertEqual(e[2]["numeric_observation"]["checks_passed"],5)
        result=demo.fixed_run("R01",self.data)
        self.assertEqual((result["diagnosis"],result["gate"]),("restart_boundary","BLOCKED"))
        self.assertEqual(self.data["traces"]["R01/iterative"]["events"][-1]["valid"],False)

    def test_fixed_regenerates_sealed_runs_for_all_cases(self):
        for cid in self.fixtures:
            with self.subTest(case=cid):
                with tempfile.TemporaryDirectory() as root:
                    result=demo.fixed_run(cid,self.data,Path(root)/"trial")
                readonly=demo.fixed_run(cid,self.data)
                self.assertEqual(readonly["evidence_digest"],result["evidence_digest"])
                self.assertTrue(result["new_chain_verified"] and result["supported"])
                self.assertEqual(result["model_calls"],0)

    def test_designed_dual_failure(self):
        f=self.fixtures["S08"]
        for ob in f["observations"].values():
            self.assertTrue(all(r["status"]=="FAIL" for r in ob["measurements"]))
        self.assertEqual(check_fixture(f),policy.ABSTAIN)

    def test_known_scientific_and_format_failures(self):
        a=self.data["traces"]["S001"]["evaluation"]
        self.assertEqual([a[k] for k in ("case","loc","predictions","reviewed")],["C01","0","4","4"])
        failed=self.data["failedTurns"][0]
        self.assertEqual(failed["category"],"DECISION_INVALID_JSON")
        self.assertEqual(failed["receipt_sha256"],self.data["traces"]["S002"]["events"][-1]["receipt_sha256"])
        b=self.data["traces"]["T0001"]["evaluation"]
        self.assertEqual([b[k] for k in ("diagnosis","correct","required_evidence_complete","supported_success")],
                         ["restart_boundary","True","False","False"])

    def test_reordering_and_unknown_observations(self):
        fixture=copy.deepcopy(self.fixtures["R02"])
        fixture["observations"]=dict(reversed(list(fixture["observations"].items())))
        self.assertEqual(check_fixture(fixture)["target"],"registration_only")
        fixture["observations"].pop("inspect_continuity_B")
        self.assertIsNone(check_fixture(fixture))

    def test_directional_change(self):
        f=copy.deepcopy(self.fixtures["S05"])
        self.assertEqual(check_fixture(f)["target"],"registration_and_visibility")
        counts=[]
        for ob in f["observations"].values():
            before=ob["off_prompt_with_visible"]
            ob["frames"][1]["visible_count"]=0
            ob["off_prompt_with_visible"]=0
            counts.append((before,ob["off_prompt_with_visible"]))
        self.assertTrue(all(after < before for before,after in counts))
        self.assertEqual(check_fixture(f)["target"],"registration_only")

    def test_malformed_and_inconsistent_numbers(self):
        for value in [True,-1,float("nan"),float("inf"),"0",None,1.5]:
            f=copy.deepcopy(self.fixtures["R02"])
            f["observations"]["inspect_continuity_B"]["frames"][1]["visible_count"]=value
            self.assertEqual(check_fixture(f), policy.ABSTAIN)
        f=copy.deepcopy(self.fixtures["R02"])
        f["observations"]["inspect_continuity_B"]["off_prompt_with_visible"]=7
        self.assertEqual(check_fixture(f),policy.ABSTAIN)

    def test_reference_isolated_from_decision_packets(self):
        for case, data in self.runtime.values():
            for arm in "ABCD":
                pkt=policy.encode_packet(arm,case,data,{},0,diagnostic)
                self.assertEqual(set(pkt),{"case","system","question","initial","observations","choices",
                                          "remaining_inspections","remaining_model_decisions_including_this_one"})
                self.assertFalse(any(k in pkt for k in ["expected","reference","reviewed","diagnosis","oracle","acceptable_answers"]))

    def test_stale_menu_and_invalid_choice(self):
        case,data=self.runtime["R02"]
        original=policy.encode_packet("D",case,data,{},0,diagnostic)
        digest=policy.digest(original)
        for bad in (-1,42,True,{},[1],"1",2.5):
            self.assertEqual(policy.decode("D",original,bad,digest),(None,None))
        swapped=copy.deepcopy(original)
        swapped["choices"].reverse()
        with self.assertRaisesRegex(ValueError,"Stale"):
            policy.decode("D",swapped,1,digest)
        packet=policy.encode_packet("A",case,data,{},0,diagnostic)
        invalid={"action":"run","reason":"resolve_question","target":"../../data"}
        self.assertEqual(policy.decode("A",packet,invalid,policy.digest(packet)),(None,None))

    def mutate_trace(self,key,mutation):
        tr=copy.deepcopy(self.data["traces"][key])
        mutation(tr)
        tr["projection_sha256"]=sha(json_bytes([tr["events"],tr["final"],tr["evaluation"]]))
        return tr

    def test_rejects_unobserved_selection_and_after_stop(self):
        tr=self.mutate_trace("C03/iterative",lambda t:t["events"][1]["decision"].update(action="select",target="sam"))
        with self.assertRaises(ValueError):
            verify_trace(tr,self.runtime)
        tr=self.mutate_trace("C03/iterative",lambda t:t["events"].append(dict(t["events"][-1],seq=4)))
        with self.assertRaisesRegex(ValueError,"terminal"):
            verify_trace(tr,self.runtime)

    def test_rejects_wrong_receipts_menu_and_cap(self):
        for mutation in (lambda t:t["events"][1].update(packet_sha256="0"*64),
                         lambda t:t["events"][4].update(observation_sha256="0"*64),
                         lambda t:t["events"][1].update(remaining_inspections=8),
                         lambda t:t["events"][8]["observation"]["frames"][1].update(visible_count=1)):
            tr=self.mutate_trace("T0005",mutation)
            with self.assertRaises(ValueError):
                verify_trace(tr,self.runtime)

    def test_terminating_failure_keeps_no_branch(self):
        tr=self.data["traces"]["S002"]
        self.assertEqual(len(tr["events"]),2)
        self.assertFalse(tr["events"][-1]["valid"])
        self.assertEqual(tr["evaluation"]["status"],"SEALED_TECHNICAL_FAILURE")
        with self.assertRaisesRegex(ValueError,"No recorded excerpt"):
            demo.run(demo.parser().parse_args(["replay","--case","R04","--policy","iterative"]))

    def test_scoring_iou_boundary_and_one_to_one(self):
        result=demo.run(demo.parser().parse_args(["check","--case","BOX-DEMO"]))["score"]
        self.assertEqual((result["emitted"],result["localized"],result["class_matched"]),(3,2,1))
        self.assertEqual(result["localization_pairs"][-1][-1],0.5)

    def test_source_digest_and_missing_source(self):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"evidence"
            shutil.copytree(HERE.parent/"evidence",dest)
            p=dest/"primary/results_by_case.csv"
            p.write_bytes(p.read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"digest"):
                project(dest)
            p.unlink()
            with self.assertRaises(FileNotFoundError):
                project(dest)

    def test_manifest_rejects_traversal_and_symlinks(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"candidate";root.mkdir()
            outside=Path(d)/"outside";outside.write_bytes(b"x")
            m=root/"SHA256SUMS.txt"
            for name in ["../outside","link","/etc/passwd"]:
                if name=="link": (root/"link").symlink_to(outside)
                m.write_text(sha(b"x")+"  "+name+"\n")
                with self.assertRaises(ValueError):
                    release_files(root)

    def test_signed_rows_and_archived_intervals(self):
        low,high=wilson(24,25)
        self.assertAlmostEqual(low,0.8045552759497747)
        self.assertAlmostEqual(high,0.9929039496133008)
        self.assertEqual(len(self.data["tables"]["audit"]),20)
        self.assertTrue(all(r["review_status"]=="PENDING" and not r["reviewer"] for r in self.data["tables"]["audit"]))

    def test_no_network_and_safe_rerun(self):
        with tempfile.TemporaryDirectory() as d, patch("socket.socket",side_effect=AssertionError("Requested network")):
            out=Path(d)/"trace.json"
            args=demo.parser().parse_args(["replay","--case","R02","--out",str(out)])
            demo.run(args)
            self.assertEqual(json.loads(out.read_text())["model_calls_now"],0)
            before=sha(out.read_bytes())
            with self.assertRaises(FileExistsError):
                demo.run(args)
            self.assertEqual(before,sha(out.read_bytes()))
            self.assertEqual(demo.fixed_run("R02",self.data)["model_calls"],0)

    def test_readme_relative_sibling_outputs(self):
        # Run the exact path forms in the reviewer README from a fresh directory.
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp).resolve()
            cwd=base/"extracted-demo"
            cwd.mkdir()
            previous=Path.cwd()
            os.chdir(cwd)
            try:
                replay=demo.parser().parse_args(["replay","--case","C03","--policy","iterative","--out","../c03_replay.json"])
                self.assertTrue(demo.run(replay)["export_verified"])
                self.assertTrue((base/"c03_replay.json").is_file())
                chain=demo.parser().parse_args(["check","--case","R02","--out","../new-r02-chain"])
                self.assertTrue(demo.run(chain)["new_chain_verified"])
                self.assertTrue((base/"new-r02-chain/seal.json").is_file())
                with self.assertRaises(FileExistsError):
                    demo.run(replay)
                # A small sealed-tree stand-in isolates the build's output and staging operations.
                # The real release's full reproducibility check also runs from a clean extracted ZIP.
                (cwd/"ui").mkdir()
                (cwd/"ui/build.py").write_text("")
                (cwd/"demo").mkdir()
                (cwd/"demo/data.json").write_bytes(b"{}\n")
                (cwd/"SHA256SUMS.txt").write_text("")
                with patch.object(demo,"ROOT",cwd), patch.object(demo,"release_files",return_value=[
                        Path("ui/build.py"),Path("demo/data.json")]), patch.object(demo,"read_checked",return_value={}), \
                        patch.object(demo,"project",return_value={}), patch.object(demo,"verify_data",return_value={}):
                    args=demo.parser().parse_args(["build","--evidence-dir","evidence","--out","../rebuilt-me295-demo"])
                    result=demo.run(args)
                    self.assertEqual(Path(result["release"]),base/"rebuilt-me295-demo")
                    self.assertTrue((base/"rebuilt-me295-demo/demo/data.json").is_file())
                    with self.assertRaises(ValueError):
                        demo.write_new("inside/sealed-release.json",{})
                target=base/"target"
                target.mkdir()
                link=cwd/"link"
                try:
                    link.symlink_to(target, target_is_directory=True)
                except OSError:
                    return  # Creating a symlink needs additional privileges on some platforms.
                for bad in ["link/nested/out.json","link/../escaped/out.json"]:
                    with self.assertRaises(ValueError):
                        demo.write_new(bad,{})
                self.assertFalse((target/"nested").exists())
                self.assertFalse((base/"escaped").exists())
            finally:
                os.chdir(previous)

    def test_schema_rejects_unknown_and_missing_fields(self):
        for mutate in (lambda t:t["events"][1].update(extra="unexpected"), lambda t:t["events"][1].pop("seq")):
            with self.assertRaisesRegex(ValueError,"fields"):
                verify_trace(self.mutate_trace("C03/iterative",mutate),self.runtime)

    @unittest.skipUnless(shutil.which("node"), "Optional browser-port parity check requires Node")
    def test_browser_port_parity(self):
        fs=list(self.fixtures.values())
        def variant(cid,edit):
            f=copy.deepcopy(self.fixtures[cid])
            edit(f["observations"])
            fs.append(f)
        for f in self.fixtures.values():
            variant(f["id"],lambda o:o.pop(next(iter(o))))
        for value in [-1,2.5,"2",None,True]:
            variant("R02",lambda o,v=value:o["inspect_continuity_A"]["frames"][1].update(visible_count=v))
        for key,val in [("saved_frames",0),("saved_off_prompt",3),("off_prompt_with_active",0),
                        ("off_prompt_with_visible",2),("scope","wrong"),("status","unavailable"),("source",[])]:
            variant("R02",lambda o,k=key,v=val:o["inspect_continuity_A"].update({k:v}))
        for key,val in [("frame",0),("pts_s",0),("frame_sha256",""),("prompt_or_refresh",True)]:
            variant("R02",lambda o,k=key,v=val:o["inspect_continuity_A"]["frames"][1].update({k:v}))
        for key,val in [("capacity",-1),("status","NO_RECORD")]:
            variant("R01",lambda o,k=key,v=val:o["inspect_restart"]["measurements"][0].update({k:v}))
        variant("R01",lambda o:o["inspect_removal"].update(measurements=[]))
        variant("R01",lambda o:o["inspect_removal"]["measurements"][1].update(capacity=4))
        variant("R01",lambda o:o["inspect_restart"].update(reason="unknown"))
        variant("R01",lambda o:o["inspect_removal"]["source"].__setitem__(0,"other"))
        for a,b in [(0,0),(1,1),(0,1),(1,0)]:
            def change(obs):
                for key,v in zip(("inspect_continuity_A","inspect_continuity_B"),(a,b)):
                    obs[key]["frames"][1]["visible_count"]=v
                    obs[key]["off_prompt_with_visible"]=v
            variant("R02",change)
        js="const fs=require('fs');const check=require(process.argv[1]);console.log(JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map(check)))"
        result=subprocess.run(["node","-e",js,str(HERE/"checker.js")],input=json.dumps(fs),capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(result.stdout), [check_fixture(f) for f in fs])
        self.assertEqual(len(fs),60)
