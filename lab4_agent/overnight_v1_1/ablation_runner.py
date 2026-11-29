#!/usr/bin/env python3
"""Run a prepared campaign through the same authorization, smoke, locking and budget gates as overnight.py."""
import sys
from pathlib import Path
import os

from policy import execute_trial

if __name__ == "__main__":
    path = Path(__file__).resolve().with_name("overnight.py")
    os.execv(sys.executable, [sys.executable, str(path), "run", *sys.argv[1:]])
