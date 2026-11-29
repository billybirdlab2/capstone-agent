#!/usr/bin/env python3
"""Lab 3-compatible headless Claude transport with Lab 4 output guards."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile


class AdapterError(ValueError):
    """Only fixed, share-safe categories are emitted, never raw credential data."""


def cli_config(exe):
    # Help text is not a capability test: some CLI versions hide flags.
    # Retain every guard in the actual invocation; unknown options fail closed.
    # The synthetic guarded probe must succeed before the owner freezes a study.
    return ['-p', '--output-format', 'json', '--tools', '', '--strict-mcp-config',
            '--mcp-config', '{"mcpServers":{}}', '--no-session-persistence',
            '--disallowedTools', '*', '--max-turns', '1', '--safe-mode']


def classify_reply(proc):
    if len(proc.stdout) > 65536:
        raise AdapterError('RESPONSE_TOO_LARGE')
    try:
        data = json.loads(proc.stdout)
    except (ValueError, TypeError):
        # Examine only enough text to classify, never print provider text.
        detail = (proc.stdout[:4096] + ' ' + proc.stderr[:4096]).lower()
        if 'not logged in' in detail or 'please run /login' in detail:
            raise AdapterError('AUTH_REQUIRED')
        if 'unknown option' in detail or 'unknown argument' in detail:
            raise AdapterError('CLI_ARGUMENT_REJECTED')
        raise AdapterError('CLI_NON_JSON_ERROR' if proc.returncode else 'CLI_NON_JSON_RESPONSE')
    if not isinstance(data, dict):
        raise AdapterError('INVALID_CLI_ENVELOPE')
    if proc.returncode or data.get('is_error') or data.get('subtype') != 'success':
        detail = str(data.get('result', ''))[:4096].lower()
        if 'not logged in' in detail or 'please run /login' in detail or 'authentication' in detail or 'unauthorized' in detail:
            raise AdapterError('AUTH_REQUIRED')
        if 'model' in detail and ('not found' in detail or 'unavailable' in detail or 'not available' in detail or 'does not exist' in detail or 'access' in detail):
            raise AdapterError('MODEL_UNAVAILABLE')
        if 'rate limit' in detail or 'usage limit' in detail or 'credit balance' in detail:
            raise AdapterError('USAGE_LIMIT')
        raise AdapterError('CLI_PROVIDER_ERROR')
    if data.get('num_turns') != 1:
        raise AdapterError('MULTI_TURN_OR_UNREPORTED')
    if data.get('permission_denials'):
        raise AdapterError('PERMISSION_DENIAL_REPORTED')
    return data


def parse_decision(raw):
    if not isinstance(raw, str):
        raise AdapterError('DECISION_NOT_TEXT')
    text = raw.strip()
    # Reuse Lab 3's fence handling; the runner still validates exact action schema.
    if text.startswith('```') and text.endswith('```'):
        text = '\n'.join(text.splitlines()[1:-1])
    try:
        return json.loads(text)
    except ValueError:
        raise AdapterError('DECISION_INVALID_JSON')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model')
    parser.add_argument('--preflight', action='store_true')
    a = parser.parse_args()
    exe = shutil.which('claude')
    if not exe:
        raise AdapterError('CLAUDE_NOT_FOUND')
    flags = cli_config(exe)
    if a.preflight:
        version = subprocess.run([exe, '--version'], timeout=10, check=True,
                                 capture_output=True, text=True).stdout.strip()
        print('Guarded argv configured:', version, ';', flags[-1],
              '; live transport qualification still required.')
        return
    if not a.model:
        raise AdapterError('MODEL_PIN_REQUIRED')
    raw = sys.stdin.buffer.read(65537)
    if len(raw) > 65536:
        raise AdapterError('PACKET_TOO_LARGE')
    p = json.loads(raw)
    sysmsg = p.pop('system')
    # Keep Lab 4 system instructions intact; use the Lab 3 temp-cwd and stdin transport.
    with tempfile.TemporaryDirectory(prefix='lab3-decision-') as wd:
        proc = subprocess.run([exe, *flags, '--model', a.model, '--system-prompt', sysmsg],
                              input=json.dumps(p), cwd=wd, text=True,
                              capture_output=True, timeout=180)
    data = classify_reply(proc)
    if set(data.get('modelUsage', {})) != {a.model}:
        raise AdapterError('MODEL_IDENTITY_MISMATCH')
    decision = parse_decision(data.get('result'))
    usage = {k: data['usage'][k] for k in ('input_tokens', 'output_tokens') if k in data.get('usage', {})}
    if data.get('total_cost_usd') is not None:
        usage['cost_usd'] = data['total_cost_usd']
    print(json.dumps({'model': a.model, 'decision': decision, 'usage': usage}))


if __name__ == '__main__':
    try:
        main()
    except AdapterError as exc:
        print('LAB4_ADAPTER_ERROR=' + str(exc), file=sys.stderr)
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print('LAB4_ADAPTER_ERROR=CLI_TIMEOUT', file=sys.stderr)
        sys.exit(1)
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError):
        print('LAB4_ADAPTER_ERROR=ADAPTER_INTERNAL_ERROR', file=sys.stderr)
        sys.exit(1)
