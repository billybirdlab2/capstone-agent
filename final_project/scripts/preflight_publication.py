"""Check that the public checkout contains the intended scientific file types."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_FILES = {"ME295_Review_Draft.json", "MAST_AUDIT_REVIEWED.csv", "MAST_AUDIT_SUMMARY.json"}
MEDIA = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".mov", ".pptx", ".zip", ".bundle"}
PATTERNS = {
    "credential signature": rb"(?:ghp_[A-Za-z0-9]{35,}|github_pat_[A-Za-z0-9_]{35,}|sk-(?:ant|proj)-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16})",
    "private key": rb"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----",
    "personal absolute path": rb"(?:/Users/|/home/)[A-Za-z0-9_.-]+/",
}


def main():
    problems = []
    files = 0
    for path in sorted(ROOT.rglob("*")):
        relative = path.relative_to(ROOT)
        if set(relative.parts) & {".git", "__pycache__"} or path.name == ".DS_Store" or path.name.startswith("._"):
            continue
        if path.is_symlink():
            problems.append(f"symlink: {relative}")
            continue
        if not path.is_file() or path.suffix == ".pyc":
            continue
        files += 1
        if (path.name in PRIVATE_FILES or path.name == ".env" or path.name.startswith(".env.")
                or path.suffix.lower() in MEDIA or path.suffix.lower() == ".pdf" and relative.parts[0] != "paper"):
            problems.append(f"file outside the documented public scope: {relative}")
        data = path.read_bytes()
        for label, pattern in PATTERNS.items():
            if re.search(pattern, data):
                problems.append(f"{label}: {relative}")
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"Publication preflight: {files} files checked; no restricted file types or known credential signatures found.")


if __name__ == "__main__":
    main()
