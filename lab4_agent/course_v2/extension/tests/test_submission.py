import argparse
import json
import tempfile
import unittest
from pathlib import Path
import sys
from zipfile import ZipFile

EXT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(EXT))
import build_submission as b
from course_outputs import digest,put


class SubmissionTests(unittest.TestCase):
    def test_optional_raw_n25_strings_and_paths_are_excluded(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"raw.json"
            put(path,dict(qualification="UNVERIFIED",collection_state="BLOCKED",private_worker="PRIVATE",commands=["SECRET"],verified_frame_count=None))
            out=b.current_n25(path)
            self.assertEqual(set(out),{"qualification","collection_state","verified_frame_count"})
            self.assertNotIn("SECRET",str(out))
            put(path,dict(committed_frames=-1))
            with self.assertRaises(ValueError): b.current_n25(path)

    def test_presence_of_templates_cannot_justify_completion(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            (root/"course.docx").write_bytes(b"course template")
            rows,ok=b.verify_templates(root,None)
            self.assertEqual(len(rows),1)
            self.assertFalse(ok)
            with self.assertRaises(ValueError): b.final_docs(root,None,root)
            self.assertFalse(b.final_docs(None,None,root))

    def test_package_rejects_unlisted_files_or_tampered_content(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            put(root/"CANDIDATE_STATUS.json",dict(verdict="NOT_READY",protocol_sha256="a"*64))
            files={"CANDIDATE_STATUS.json":digest(root/"CANDIDATE_STATUS.json")}
            put(root/"MANIFEST.json",dict(schema_version=1,protocol_sha256="a"*64,files=files))
            files["MANIFEST.json"]=digest(root/"MANIFEST.json")
            (root/"SHA256SUMS.txt").write_text("".join(v+"  "+k+"\n" for k,v in sorted(files.items())))
            self.assertEqual(len(b.check(root)),3)
            outside=root/"secret.txt"
            outside.write_text("never include")
            with self.assertRaises(ValueError): b.check(root)
            outside.unlink()
            (root/"CANDIDATE_STATUS.json").write_text("{}")
            with self.assertRaises(ValueError): b.check(root)

    def test_owner_review_requires_real_booleans_and_study_digest(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"review.json"
            o=dict.fromkeys(b.OWNER_FLAGS,False)
            o.update(reviewer="Student",review_date="2026-11-28",protocol_sha256="a"*64,repository_url="",
                     code_commit="",templates={},approved_documents={})
            put(f,o)
            self.assertFalse(b.owner_review(f,"a"*64)["checked_privacy"])
            with self.assertRaises(ValueError): b.owner_review(f,"b"*64)
            o["checked_privacy"]="yes"
            put(f,o)
            with self.assertRaises(ValueError): b.owner_review(f,"a"*64)


if __name__ == "__main__":
    unittest.main()
