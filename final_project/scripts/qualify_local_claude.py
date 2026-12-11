"""Qualify a locally installed Claude transport and run a separately recorded trial.

The historical adapter, model pin, policy, tools, and output guards remain intact.
Qualification authorizes two harmless probes; a later run has its own authorization
and the original arm-specific call cap. No command runs a model by default.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / 'reviewer_release'
sys.path.insert(0, str(REVIEW))
sys.path.insert(0, str(REVIEW / 'demo/vendor'))
import live_runner as historical
import policy
import diagnostic_runner as diagnostic
import rich_common
from release_integrity import verify_scientific_sources
from protocol import loads


def stamp():
    return datetime.now(timezone.utc).isoformat()


def digest_file(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(chunk)
    return value.hexdigest()


def new_output(path):
    out = historical.safe_output_path(path)
    if out == ROOT or ROOT in out.parents or out.resolve() != out:
        raise ValueError('Choose a new output directory outside the submitted repository.')
    out.mkdir(parents=False, exist_ok=False, mode=0o700)
    return out


def source_context():
    verify_scientific_sources()
    adapter = REVIEW / 'demo/vendor/engine/claude_adapter.py'
    runner_file = REVIEW / 'demo/vendor/engine/runner.py'
    historical.read_bound(adapter, policy.ADAPTER_HASH)
    historical.read_bound(runner_file, policy.RUNNER_HASH)
    if not os.access(adapter, os.X_OK):
        raise ValueError('ADAPTER_NOT_EXECUTABLE: chmod +x reviewer_release/demo/vendor/engine/claude_adapter.py')
    runner = rich_common.load_kit(REVIEW / 'demo/vendor', 'engine/runner.py')
    return runner, {'model': historical.MODEL, 'adapter': str(adapter), 'adapter_sha256': policy.ADAPTER_HASH}


def installation(runner):
    executable = shutil.which('claude')
    if not executable:
        raise ValueError('CLAUDE_NOT_FOUND')
    executable = Path(executable).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='me295-version-') as folder:
        proc = subprocess.run([str(executable), '--version'], capture_output=True, text=True,
                              timeout=15, check=True, cwd=folder, env=runner.claude_environment())
    version = proc.stdout.strip()
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?: \(Claude Code\))?', version):
        raise ValueError('UNRECOGNIZED_CLI_VERSION')
    return {'cli_version': version, 'cli_executable_sha256': digest_file(executable),
            'model': historical.MODEL, 'adapter_sha256': policy.ADAPTER_HASH,
            'runner_sha256': policy.RUNNER_HASH}


def reserve(out, call_number, packet):
    historical.save_new(out / f'call-{call_number:02d}-reserved.json', {
        'call': call_number, 'request_sha256': policy.digest(packet), 'utc': stamp()})


def qualify(args):
    if not args.authorize_fresh:
        raise ValueError('Add --authorize-fresh to authorize at most two transport probes.')
    runner, lock = source_context()
    installed = installation(runner)
    policy.check_auth(runner)
    out = new_output(args.out)
    historical.save_new(out / 'authorization.json', {'purpose': 'local_transport_qualification',
        'max_model_calls': 2, 'started_utc': stamp(), **installed})
    completed = []
    try:
        for number, (packet, expected) in enumerate(policy.probe_packets(), 1):
            reserve(out, number, packet)
            answer, receipt = runner.model_turn(lock, packet)
            policy.safe_receipt(receipt)
            historical.save_new(out / f'probe-{number:02d}.json',
                {'packet': packet, 'answer': answer, 'receipt': receipt})
            if receipt.get('error') or not policy.same(answer, expected):
                raise ValueError(receipt.get('adapter_error', receipt.get('error', 'PROBE_ANSWER_MISMATCH')))
            completed.append(number)
        result = {'status': 'qualified', 'scope': 'two guarded JSON transport probes',
                  'qualified_utc': stamp(), 'probes_passed': completed, **installed}
        historical.save_new(out / 'qualification.json', result)
        print(json.dumps(result, indent=2))
        print('Use this qualification with a separately authorized run: ' + str(out / 'qualification.json'))
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        historical.save_new(out / 'qualification_failed.json',
            {'status': 'failed', 'reason': str(exc) if isinstance(exc, ValueError) else type(exc).__name__,
             'probes_passed': completed})
        raise


def run(args):
    if not args.authorize_fresh:
        raise ValueError('Add --authorize-fresh to authorize this single bounded trial.')
    runner, lock = source_context()
    installed = installation(runner)
    prior = loads(args.qualification.read_bytes())
    if prior.get('status') != 'qualified' or prior.get('probes_passed') != [1, 2]:
        raise ValueError('A successful two-probe qualification is required.')
    if any(prior.get(k) != v for k, v in installed.items()):
        raise ValueError('Transport changed since qualification. Qualify the installed version again.')
    policy.check_auth(runner)
    data = loads(historical.read_bound(REVIEW / 'demo/fixtures/tracking' / (args.case + '.json'),
                                      historical.TRACK_HASHES[args.case]))
    rich_common.validate_data(data)
    out = new_output(args.out)
    protocol = {'purpose': 'additional_fresh_local_trial', 'case': args.case, 'policy': args.policy,
                'max_inspections': 2, 'max_model_calls': historical.LIMITS[args.policy],
                'source_case_sha256': historical.TRACK_HASHES[args.case],
                'qualification_sha256': digest_file(args.qualification), 'started_utc': stamp(), **installed}
    historical.save_new(out / 'authorization.json', protocol)
    calls = []
    try:
        def call(packet):
            number = len(calls) + 1
            if number > historical.LIMITS[args.policy]:
                raise ValueError('CALL_BUDGET_EXHAUSTED')
            reserve(out, number, packet)
            calls.append(number)
            answer, receipt = runner.model_turn(lock, packet)
            return answer, receipt, number
        case = {'id': args.case, 'kind': data['kind']}
        slot = {'case_id': args.case, 'slot_id': 'LOCAL-' + args.case, 'cohort': 'real', 'arm': args.policy}
        protocol_hash = policy.digest(protocol)
        trial = out / 'trial'
        final = policy.execute_trial(trial, slot, case, data, diagnostic, protocol_hash, call=call, mode='fresh')
        policy.verify_trial(trial, slot, case, data, diagnostic, protocol_hash, mode='fresh')
        references = loads((REVIEW / 'demo/data.json').read_bytes())['fixtures']
        reference = next(item for item in references if item['id'] == args.case)
        observed = {name: diagnostic.dispatch(data, name) for name in final['observed_tools']}
        missing = sorted(set(reference['required_tools']) - set(observed))
        independently_derived = policy._audited_terminal(data['kind'], observed)
        answer = final['diagnosis'] or 'needs_human'
        independent_answer = (independently_derived['target'] or 'needs_human') if independently_derived else None
        supported = bool(not final['failure_category'] and not missing
                         and answer == reference['expected'] == independent_answer)
        result = {'status': 'recorded', 'trace_verified': True, 'new_model_calls_reserved': len(calls),
                  'scientific_cohort': 'additional trial outside the paper results',
                  'independent_evaluation': {'supported': supported, 'expected': reference['expected'],
                      'missing_required_tools': missing, 'independently_derived_answer': independent_answer},
                  'final': final}
        historical.save_new(out / 'result.json', result)
        print(json.dumps(result, indent=2))
        if final['failure_category']:
            raise ValueError('Trial stopped with recorded failure: ' + final['failure_category'])
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        if not (out / 'result.json').exists():
            historical.save_new(out / 'result.json', {'status': 'stopped', 'new_model_calls_reserved': len(calls),
                'reason': str(exc) if isinstance(exc, ValueError) else type(exc).__name__})
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    q = sub.add_parser('qualify', help='Authorize two guarded format probes on the installed CLI')
    q.add_argument('--out', type=Path, required=True)
    q.add_argument('--authorize-fresh', action='store_true')
    r = sub.add_parser('run', help='Run one capped investigation on a qualified installation')
    r.add_argument('--qualification', type=Path, required=True)
    r.add_argument('--case', choices=tuple(historical.TRACK_HASHES), required=True)
    r.add_argument('--policy', choices=tuple(historical.LIMITS), required=True)
    r.add_argument('--out', type=Path, required=True)
    r.add_argument('--authorize-fresh', action='store_true')
    args = parser.parse_args()
    (qualify if args.command == 'qualify' else run)(args)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit('STOPPED: ' + (str(exc) if isinstance(exc, ValueError) else type(exc).__name__))
