"""Offline input-integrity, freeze, schedule and blinded-fixture regression tests."""
import collections
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import build_controls as controls
import plan


def get_kit():
    return Path(os.environ.get("ME295_KIT", Path.home()/"Downloads/ME295_Lab4_Course_Kit_v2_1")).resolve()


class SourcesAndDesign(unittest.TestCase):
    def test_balanced_schedule_every_profile(self):
        fixtures = controls.synthetic_cases()
        for name,(repeats,stress,cap) in plan.PROFILES.items():
            records = plan._mock_records() + (fixtures if stress else [])
            cases = {c["id"]:c for c,_,_ in records}
            rows = plan.schedule_for(cases,name,plan.SEED)
            self.assertEqual(rows,plan.schedule_for(cases,name,plan.SEED))
            self.assertNotEqual(rows,plan.schedule_for(cases,name,plan.SEED-1))
            self.assertEqual(cap, sum(r["max_calls"] for r in rows)+2)
            self.assertEqual(len(rows),len({r["slot_id"] for r in rows}))
            self.assertEqual(len(rows),5*repeats*4 + (48 if stress else 0))
            self.assertEqual([r["cohort"] for r in rows], sorted(r["cohort"] for r in rows))
            block_rows = collections.defaultdict(list)
            for row in rows:
                block_rows[row["block"]].append(row)
            for batch in block_rows.values():
                self.assertEqual({r["arm"] for r in batch},set("ABCD"))
                self.assertEqual(len({(r["case_id"],r["repeat"]) for r in batch}),1)
                self.assertEqual(sum(r["max_calls"] for r in batch),10)

    def test_blinding_and_schema_of_all_twelve_fixtures(self):
        rc,_ = plan.original_modules(get_kit())
        records = controls.synthetic_cases()
        self.assertEqual(records,controls.synthetic_cases())
        self.assertNotEqual([r["fixture_id"] for _,_,r in records],
                            [r["fixture_id"] for _,_,r in controls.synthetic_cases(72)])
        self.assertEqual(sorted(c["id"] for c,_,_ in records),["S%02d" % i for i in range(1,13)])
        for c,data,ref in records:
            self.assertNotIn("fixture_id",c)
            self.assertNotIn("acceptable_answers",c)
            rc.validate_data(data)
            self.assertEqual(c["artifact_sha256"],plan.digest(plan.canon(data)+b"\n"))
            self.assertEqual(ref["acceptable_answers"],[controls.ORACLE[int(ref["fixture_id"][1:])-1]])
            if data["kind"] in ("technical_window","saved_window"):
                self.assertEqual([r["frame_sha256"] for r in data["lanes"]["A"]],
                                 [r["frame_sha256"] for r in data["lanes"]["B"]])
                self.assertTrue(all(r["pts_s"] >= 101 for r in data["lanes"]["A"]))

    def test_synthetic_checksum_and_original_ambiguous_limitation(self):
        rc,dr=plan.original_modules(get_kit())
        for case,data,r in controls.synthetic_cases():
            acts = []
            obs = {}
            while True:
                a = dr.deterministic(case["kind"],obs,2-len(obs))
                if a["action"] != "inspect":
                    break
                acts.append(a["target"])
                obs[a["target"]] = dr.dispatch(data, a["target"])
            self.assertEqual(acts,r["required_tools"])
            if r["fixture_id"] == "S12":
                self.assertIn(a["target"], ["other_restart_failure","removal_failure"])
                self.assertEqual(r["acceptable_answers"], ["needs_human"])
            else:
                self.assertIn(a["target"],r["acceptable_answers"])

    def test_changed_case_reference_schedule_and_code_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            run = Path(d)/"run"
            protocol,rows,cases=plan.prepare_mock(run,get_kit())
            self.assertEqual(protocol["mode"],"mock")
            self.assertEqual(set(protocol["prompts"]["arm_systems"]), set("ABCD"))
            for file in ("runtime/artifacts/R01.json","offline_only/references.json","schedule.csv",
                         "runtime/cases.json","locations.json","protocol.sha256"):
                p=run/file
                content=p.read_bytes()
                p.write_bytes(content+b" ")
                # Trailing whitespace in a textual digest is permitted; replace the actual digest instead.
                if file=="protocol.sha256":
                    p.write_text("0"*64+"\n")
                with self.assertRaises(ValueError, msg=file):
                    plan.load(run)
                p.write_bytes(content)
            with mock.patch.object(plan,"code_digests",return_value={"attacker.py": "0"*64}):
                with self.assertRaisesRegex(ValueError,"code has changed"):
                    plan.load(run)
            self.assertEqual(len(plan.load(run)[1]),168)

    def test_source_read_only_and_missing_owner_lock_not_fabricated(self):
        with tempfile.TemporaryDirectory() as d:
            kit=get_kit()
            base=Path(d)
            rich=base/"course-v21"/"rich"
            rich.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "diagnostic.lock"):
                plan.prepare(base/"overnight"/"run",kit,rich)
            self.assertFalse((base/"overnight"/"run").exists())
            self.assertEqual(list(rich.iterdir()),[])
            with self.assertRaisesRegex(ValueError,"separate"):
                plan.prepare(rich/"bad",kit,rich)
            with self.assertRaisesRegex(ValueError,"Owner"):
                plan.prepare(base/"mock",kit,None)
            self.assertEqual(plan.prepare_mock(base/"mock",kit,profile="core")[0]["mode"],"mock")
            with self.assertRaisesRegex(ValueError,"new run"):
                plan.prepare_mock(base/"mock",kit)

    def test_original_lock_and_typed_review_validated_together_offline(self):
        # This isolated temporary fixture constructs no research campaign and invokes no transport.
        kit = get_kit()
        rc,dr = plan.original_modules(kit)
        with tempfile.TemporaryDirectory() as tmp:
            rich = Path(tmp).resolve()/"rich"
            originals = plan._mock_records()
            cases = [case for case,_,_ in originals]
            for c,data,_ in originals:
                plan.putj(rich/"runtime/artifacts"/(c["id"]+".json"),data)
            mf = rich/"runtime/cases.json"
            plan.putj(mf,cases)
            refs = [dict(r, approved=True, reference_status="REVIEWED", reviewer="ARTIFICIAL_TEST",
                         date="2000-01-01", inspected="numeric fixture", limitations="scripted only")
                    for _,_,r in originals]
            rp = rich/"offline_only/reviewed_reference.json"
            plan.putj(rp,dict(schema_version=1, manifest_sha256=plan.hfile(mf),cases=refs))
            v12=kit/plan.V12
            lock = dict(schema_version=1, case_ids=[c["id"] for c in cases],manifest_sha256=plan.hfile(mf),
                        reference_sha256=plan.hfile(rp),kit=str(v12),model=plan.MODEL,tool_cap=2,
                        adapter=str(v12/"engine/claude_adapter.py"),adapter_sha256=plan.ENGINE["engine/claude_adapter.py"],
                        kit_runner_sha256=plan.ENGINE["engine/runner.py"],code_sha256=plan.EXTENSION,
                        prompt_sha256=plan.HISTORICAL_PROMPT,registry_sha256=plan.digest(plan.canon(rc.REGISTRY)),
                        python="3.9",claude_cli="ARTIFICIAL",frozen_at="2000-01-01")
            lf=rich/"diagnostic.lock.json"
            side=rich/"diagnostic.lock.sha256"
            plan.putj(lf,lock)
            plan.put(side,(plan.hfile(lf)+"\n").encode())
            with self.assertRaisesRegex(ValueError,"differs from the reviewed export"):
                plan._source(kit,rich)
            for approved in (True,False):
                refs[0]["approved"] = approved
                rp.write_bytes(plan.canon(dict(schema_version=1, manifest_sha256=plan.hfile(mf),cases=refs))+b"\n")
                lock["reference_sha256"]=plan.hfile(rp)
                lf.write_bytes(plan.canon(lock)+b"\n")
                side.write_text(plan.hfile(lf)+"\n")
                with mock.patch.object(plan,"HISTORICAL_LOCK",plan.digest(plan.canon(lock))), \
                     mock.patch.object(plan,"HISTORICAL_REFERENCE",plan.hfile(rp)):
                    if approved:
                        verified,_ = plan._source(kit,rich)
                        self.assertEqual(len(verified),5)
                    else:
                        with self.assertRaisesRegex(ValueError,"approval"):
                            plan._source(kit,rich)

    def test_qualified_import_accepts_root_alias_and_rejects_member_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            alt=Path(d)/"alias"
            alt.symlink_to(get_kit(),target_is_directory=True)
            rc,dr=plan.original_modules(alt)
            self.assertEqual(dr.MODEL,plan.MODEL)
            self.assertEqual(rc.KIT_DIGESTS["engine/runner.py"],plan.ENGINE["engine/runner.py"])
            probe=Path(d)/"escape"
            probe.symlink_to(alt/"extension/protocol.py")
            with self.assertRaisesRegex(ValueError,"symbolic link"):
                plan.child(Path(d), "escape")
            with self.assertRaisesRegex(ValueError,"Illegal input"):
                plan.child(Path(d), "../outside")
