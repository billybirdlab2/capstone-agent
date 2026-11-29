"""Mock-only compatibility tests; no provider or research access."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
import runner
import claude_adapter as adapter

class TransportTests(unittest.TestCase):
    def test_login_failure_classification(self):
        p=subprocess.CompletedProcess([],1,json.dumps({'is_error':True,'result':'Not logged in · Please run /login','modelUsage':{}}),'')
        with self.assertRaisesRegex(adapter.AdapterError,'AUTH_REQUIRED'):
            adapter.classify_reply(p)

    def test_fenced_json(self):
        self.assertEqual(adapter.parse_decision('```json\n{"ok":true}\n```'),{'ok':True})

    def test_reject_multi_turn(self):
        p=subprocess.CompletedProcess([],0,json.dumps({'subtype':'success','num_turns':2,'is_error':False}),'')
        with self.assertRaisesRegex(adapter.AdapterError,'MULTI_TURN_OR_UNREPORTED'):
            adapter.classify_reply(p)

    def test_guarded_argv_retains_all_restrictions(self):
        flags = adapter.cli_config('unused')
        self.assertEqual(flags[flags.index('--max-turns')+1], '1')
        self.assertEqual(flags[flags.index('--tools')+1], '')
        self.assertEqual(flags[flags.index('--disallowedTools')+1], '*')
        self.assertIn('--safe-mode', flags)
        self.assertIn('--strict-mcp-config', flags)
        self.assertIn('--no-session-persistence', flags)

    def test_unsupported_guard_rejected(self):
        p = subprocess.CompletedProcess([], 1, '', 'error: unknown option --safe-mode')
        with self.assertRaisesRegex(adapter.AdapterError, 'CLI_ARGUMENT_REJECTED'):
            adapter.classify_reply(p)

    def test_environment_allowlist(self):
        with patch.dict(os.environ,{'USER':'test-user','LOGNAME':'test-user','CLAUDE_CONFIG_DIR':'/test/config','UNRELATED_SECRET':'not-passed'},clear=False):
            e=runner.claude_environment()
            self.assertEqual(e['USER'],'test-user')
            self.assertEqual(e['LOGNAME'],'test-user')
            self.assertEqual(e['CLAUDE_CONFIG_DIR'],'/test/config')
            self.assertNotIn('UNRELATED_SECRET',e)

    def test_mock_transport_probes_and_error_receipt(self):
        # Test both the real subprocess chain and CLI flags using a local mock.
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'claude'
            path.write_text('''#!/usr/bin/env python3
import os,sys,json
args=sys.argv[1:]
if args==['--version']: print('2.1.332 (Claude Code)');sys.exit(0)
if args==['--help']:
    print('--print --output-format --model --tools --strict-mcp-config --mcp-config --no-session-persistence');sys.exit(0)
if args==['auth','status']:print('{"loggedIn":true}');sys.exit(0)
assert args[0]=='-p' and args[args.index('--tools')+1]==''
assert args[args.index('--mcp-config')+1]=='{"mcpServers":{}}'
assert '--no-session-persistence' in args and '--strict-mcp-config' in args
if '--safe-mode' in args:
    assert args[args.index('--max-turns')+1]=='1' and args[args.index('--disallowedTools')+1]=='*'
    assert os.environ.get('USER') and os.environ.get('LOGNAME')
    assert 'UNRELATED_SECRET' not in os.environ
    if os.environ.get('CLAUDE_CONFIG_DIR')=='TEST_AUTH_FAILURE':
        print(json.dumps({'is_error':True,'result':'Not logged in · Please run /login'}));sys.exit(1)
    result={'action':'needs_human','target':None,'reason':'unresolved'}
else: result={'ok':True}
print(json.dumps({'subtype':'success','num_turns':1,'is_error':False,'modelUsage':{'claude-opus-5-5':{}},'result':json.dumps(result),'usage':{'input_tokens':1,'output_tokens':1},'total_cost_usd':0.0}))
''')
            path.chmod(0o700)
            env=dict(os.environ,PATH=td+os.pathsep+os.environ['PATH'],UNRELATED_SECRET='mock')
            cmd=[sys.executable,str(Path(__file__).resolve().parents[1]/'transport_check.py'),'--live']
            p=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=30)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            self.assertIn('LAB3_TRANSPORT=PASS',p.stdout)
            self.assertIn('LAB4_GUARDED_TRANSPORT=PASS',p.stdout)
            p=subprocess.run(cmd+['--guarded-only'],env=env,capture_output=True,text=True,timeout=30)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            self.assertIn('LAB3_TRANSPORT=SKIPPED',p.stdout)
            self.assertIn('LAB4_GUARDED_TRANSPORT=PASS',p.stdout)
            env['CLAUDE_CONFIG_DIR']='TEST_AUTH_FAILURE'
            p=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=30)
            self.assertEqual(p.returncode,1,p.stdout+p.stderr)
            self.assertIn('LAB3_TRANSPORT=PASS',p.stdout)
            self.assertIn('LAB4_GUARDED_TRANSPORT=BLOCKED AUTH_REQUIRED',p.stdout)
            self.assertNotIn('Not logged in · Please run /login',p.stdout)

if __name__=='__main__': unittest.main()
