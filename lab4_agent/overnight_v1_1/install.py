#!/usr/bin/env python3
"""Install the manifest's exact members into a new directory, using an atomic rename."""
import fcntl
import hashlib
import os
from pathlib import Path
import re
import shutil
import tempfile

def members(root):
    manifest = root/'SHA256SUMS.txt'
    rows = {}
    for line in manifest.read_text().splitlines():
        expected,name=line.split('  ',1)
        path=root/name
        if (not re.fullmatch('[0-9a-f]{64}',expected) or path.resolve().relative_to(root).as_posix()!=name
                or not path.is_file() or name in rows or hashlib.sha256(path.read_bytes()).hexdigest()!=expected):
            raise ValueError('Kit verification failed for '+name)
        rows[name]=expected
    if not rows:
        raise ValueError('Empty kit manifest.')
    return rows

def main():
    source=Path(__file__).resolve().parent
    base=Path.home()/'ME295'
    base.mkdir(mode=0o700,exist_ok=True)
    base=base.resolve()
    target=base/'lab4-overnight-ablation-v1_1'
    files=members(source)
    with (base/'.overnight-install.lock').open('a') as fp:
        fcntl.flock(fp,fcntl.LOCK_EX)
        if target.exists() or target.is_symlink():
            if target.is_symlink() or not target.is_dir() or members(target)!=files:
                raise ValueError('Existing installation differs. Preserved '+str(target))
        else:
            with tempfile.TemporaryDirectory(prefix='.overnight-install-',dir=base) as temp:
                stage=Path(temp)/'kit'
                stage.mkdir(mode=0o700)
                for name in list(files)+['SHA256SUMS.txt']:
                    copied=stage/name
                    copied.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copy2(source/name,copied)
                if members(stage)!=files:
                    raise ValueError('Staged installation failed verification.')
                stage.rename(target)
    print('Verified installation:',target)

if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError) as error:
        raise SystemExit(str(error))
