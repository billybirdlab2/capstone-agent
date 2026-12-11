"""Exercise the additive transport safeguards with zero external calls."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

import qualify_local_claude as local


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.addCleanup(self.tmp.cleanup)
        self.installed = {'cli_version': '9.9.9 (Claude Code)', 'cli_executable_sha256': 'a' * 64,
                          'model': local.historical.MODEL, 'adapter_sha256': local.policy.ADAPTER_HASH,
                          'runner_sha256': local.policy.RUNNER_HASH}

    def receipt(self, answer):
        wire = json.dumps({'model': local.historical.MODEL, 'decision': answer, 'usage': {}}).encode() + b'\n'
        return {'exit_code': 0, 'model': local.historical.MODEL, 'usage': {}, 'latency_s': 0,
                'observed_stdout_sha256': local.policy.sha(wire), 'response_length_exceeded': False}

    def test_authorization_precedes_output_and_transport(self):
        args = argparse.Namespace(authorize_fresh=False, out=self.root / 'forbidden')
        with mock.patch.object(local, 'source_context') as context:
            with self.assertRaisesRegex(ValueError, 'authorize-fresh'):
                local.qualify(args)
        context.assert_not_called()
        self.assertFalse(args.out.exists())

    def test_first_probe_failure_stops_before_second_call(self):
        args = argparse.Namespace(authorize_fresh=True, out=self.root / 'failed')
        runner = mock.Mock()
        runner.model_turn.return_value = (99, self.receipt(99))
        with mock.patch.object(local, 'source_context', return_value=(runner, {})), \
             mock.patch.object(local, 'installation', return_value=self.installed), \
             mock.patch.object(local.policy, 'check_auth', return_value=True):
            with self.assertRaisesRegex(ValueError, 'PROBE_ANSWER_MISMATCH'):
                local.qualify(args)
        self.assertEqual(runner.model_turn.call_count, 1)
        self.assertTrue((args.out / 'call-01-reserved.json').exists())
        self.assertFalse((args.out / 'call-02-reserved.json').exists())
        self.assertFalse((args.out / 'qualification.json').exists())

    def test_changed_binary_rejected_before_auth_or_model(self):
        qualified = self.root / 'qualification.json'
        qualified.write_text(json.dumps({'status': 'qualified', 'probes_passed': [1, 2], **self.installed}))
        args = argparse.Namespace(authorize_fresh=True, qualification=qualified)
        changed = dict(self.installed, cli_executable_sha256='b' * 64)
        runner = mock.Mock()
        with mock.patch.object(local, 'source_context', return_value=(runner, {})), \
             mock.patch.object(local, 'installation', return_value=changed), \
             mock.patch.object(local.policy, 'check_auth') as auth:
            with self.assertRaisesRegex(ValueError, 'Transport changed'):
                local.run(args)
        runner.model_turn.assert_not_called()
        auth.assert_not_called()

    def test_qualified_trial_retains_original_two_call_limit_and_trace_verification(self):
        qualified = self.root / 'qualification.json'
        qualified.write_text(json.dumps({'status': 'qualified', 'probes_passed': [1, 2], **self.installed}))
        args = argparse.Namespace(authorize_fresh=True, qualification=qualified, case='R02', policy='C', out=self.root / 'trial')
        runner = mock.Mock()
        def answer(lock, packet):
            choice = next(v for v in packet['choices'] if v['action'] == 'inspect' and v['target'] in {'inspect_continuity_A', 'inspect_continuity_B'})
            return choice, self.receipt(choice)
        runner.model_turn.side_effect = answer
        with mock.patch.object(local, 'source_context', return_value=(runner, {})), \
             mock.patch.object(local, 'installation', return_value=self.installed), \
             mock.patch.object(local.policy, 'check_auth', return_value=True), \
             contextlib.redirect_stdout(io.StringIO()):
            local.run(args)
        result = json.loads((args.out / 'result.json').read_text())
        self.assertTrue(result['trace_verified'])
        self.assertTrue(result['independent_evaluation']['supported'])
        self.assertEqual(result['new_model_calls_reserved'], 2)
        self.assertEqual(result['final']['diagnosis'], 'registration_only')
        self.assertEqual(result['final']['inspections'], 2)
        self.assertEqual(len(list(args.out.glob('call-*-reserved.json'))), 2)
        self.assertFalse((args.out / 'call-03-reserved.json').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
