"""Cross-platform regression tests for macOS-style symlinked temp roots."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "reviewer_release"))
from live_runner import safe_output_path


class TemporaryPathTests(unittest.TestCase):
    def test_symlinked_temp_root_is_normalized_for_offline_children(self):
        # Mimic macOS /var -> /private/var with a disposable directory alias.
        with tempfile.TemporaryDirectory() as dirname:
            parent = Path(dirname).resolve()
            real = parent / "real"
            real.mkdir()
            alias = parent / "system-temp-alias"
            alias.symlink_to(real, target_is_directory=True)
            environment = os.environ.copy()
            environment["TMPDIR"] = str(alias)
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/reproduce_examples.py")],
                cwd=ROOT, env=environment, capture_output=True, text=True, timeout=45,
            )
            self.assertEqual(result.returncode, 0, result.stdout + "\n" + result.stderr)
            self.assertIn("ALL OFFLINE REPRODUCTION CHECKS PASSED", result.stdout)

    def test_untrusted_symlink_paths_are_still_rejected(self):
        # The original policy must continue rejecting user-created links.
        with tempfile.TemporaryDirectory() as dirname:
            parent = Path(dirname).resolve()
            real = parent / "real"
            real.mkdir()
            alias = parent / "untrusted-link"
            alias.symlink_to(real, target_is_directory=True)
            for unsafe in (alias / "out.json", alias / ".." / "escape.json"):
                with self.subTest(unsafe=unsafe):
                    with self.assertRaisesRegex(ValueError, "Symlinked output path"):
                        safe_output_path(unsafe)
            self.assertFalse((parent / "escape.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
