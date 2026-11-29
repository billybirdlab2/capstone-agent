#!/usr/bin/env python3
"""Compare the exact Lab 3 CLI transport with the guarded Lab 4 invocation.
The optional live tests use harmless synthetic prompts, never research data.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/'engine'))
import runner
import claude_adapter

MODEL = 'claude-opus-5-5'


def auth_status(exe, env, label):
    try:
        with tempfile.TemporaryDirectory(prefix='lab4-auth-status-') as cwd:
            p = subprocess.run([exe, 'auth', 'status'], cwd=cwd, env=env,
                               capture_output=True, text=True, timeout=30)
        d = json.loads(p.stdout)
        status = d.get('loggedIn')
        msg = 'PASS' if status is True else 'NOT_LOGGED_IN' if status is False else 'UNVERIFIED'
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        msg = 'UNVERIFIED'
    print(label + ': ' + msg, flush=True)
    return msg


def legacy_probe(exe):
    # Exact command pattern from Supporting_Materials/lab3_route_demo/run_demo.py:cli_turn.
    args = [exe, '-p', '--output-format', 'json', '--tools', '', '--strict-mcp-config',
            '--mcp-config', '{"mcpServers":{}}', '--no-session-persistence', '--model', MODEL]
    with tempfile.TemporaryDirectory(prefix='lab3-decision-') as cwd:
        p = subprocess.run(args, cwd=cwd,
                           input='This is a harmless transport check. Return exactly {"ok":true} as JSON.',
                           capture_output=True, text=True, timeout=180)
    d = claude_adapter.classify_reply(p)
    if set(d.get('modelUsage', {})) != {MODEL}:
        raise claude_adapter.AdapterError('MODEL_IDENTITY_MISMATCH')
    result = claude_adapter.parse_decision(d.get('result'))
    if result != {'ok': True}:
        raise claude_adapter.AdapterError('PROBE_RESPONSE_MISMATCH')
    print('LAB3_TRANSPORT=PASS; model='+MODEL, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--live', action='store_true', help='Authorize at most two fresh nonresearch model calls')
    p.add_argument('--guarded-only', action='store_true', help='Skip already-passed historical probe; one guarded synthetic call')
    a = p.parse_args()
    exe = shutil.which('claude')
    if not exe:
        print('CLAUDE_NOT_FOUND'); return 1
    print('Executable:', exe)
    print('Version:', subprocess.check_output([exe,'--version'],text=True,timeout=10).strip())
    normal = auth_status(exe, os.environ.copy(), 'Normal shell auth')
    restricted = auth_status(exe, runner.claude_environment(), 'Lab 4 auth context')
    if normal == 'NOT_LOGGED_IN':
        print('STOP: normal CLI is not logged in. Restore authorized login before fresh runs.');return 1
    if not a.live:
        print('No inference made. Run with --live for the two transport probes.');return 0
    if a.guarded_only:
        print('LAB3_TRANSPORT=SKIPPED (owner previously recorded PASS)')
    else:
        try:
            legacy_probe(exe)
        except (claude_adapter.AdapterError, OSError, ValueError, subprocess.SubprocessError) as exc:
            print('LAB3_TRANSPORT=BLOCKED', str(exc) if isinstance(exc,claude_adapter.AdapterError) else type(exc).__name__)
            return 1
    try:
        flags=claude_adapter.cli_config(exe)
        print('Guarded invocation:', flags)
    except (claude_adapter.AdapterError, OSError, subprocess.SubprocessError) as exc:
        print('LAB4_GUARDED_TRANSPORT=BLOCKED', str(exc) if isinstance(exc,claude_adapter.AdapterError) else type(exc).__name__)
        return 1
    adapter=ROOT/'engine'/'claude_adapter.py'
    lock={'adapter':str(adapter),'adapter_sha256':hashlib.sha256(adapter.read_bytes()).hexdigest(),'model':MODEL}
    packet={'system': 'Harmless transport test. Return exactly one JSON object with action, target and reason. Choose the only listed action.',
            'case':'PROBE','choices':[['needs_human',None]],'reasons':['unresolved']}
    result, receipt=runner.model_turn(lock,packet)
    print('Guarded transport receipt:',json.dumps(receipt,sort_keys=True))
    if result != {'action':'needs_human','target':None,'reason':'unresolved'}:
        print('LAB4_GUARDED_TRANSPORT=BLOCKED',receipt.get('adapter_error',receipt.get('error','PROBE_RESPONSE_MISMATCH')))
        print('Do not start study. Lab 3 transport succeeded; inspect guarded configuration/auth differences.')
        return 1
    print('LAB4_GUARDED_TRANSPORT=PASS; guarded probe passed. Prepare a new frozen study.')
    return 0

if __name__=='__main__':
    sys.exit(main())
