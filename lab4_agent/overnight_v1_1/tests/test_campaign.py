"""Budget, reservation durability, process-ownership and provider boundary regression tests."""
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import campaign as c
import policy


class CampaignContracts(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        (self.root/'protocol.sha256').write_text('a'*64+'\n')
        self.p={'mode':'mock','max_calls':422}
        self.auth=c.auth(self.root,self.p,422,6,10,'fixture')
        self.packet=policy.probe_packets()[0][0]

    def worker(self, fn=policy.mock_call, cap=422, guard=True):
        a=dict(self.auth)
        if not guard:
            a['max_reported_usd']=None
        return c.Worker(self.root,a,cap,fn)

    def test_reservation_precedes_subprocess_and_is_never_refunded(self):
        def interrupted(packet):
            self.assertEqual(c.read_ledger(self.root)[-1]['event'],'reserve')
            raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.worker(interrupted).call('T0001',self.packet)
        w=self.worker()
        self.assertEqual(c.resources(w.events)['uncertain'],1)
        with self.assertRaisesRegex(c.Stop,'COST_UNKNOWN'):
            w.guard()

    def test_cost_coverage_and_cost_stop(self):
        def costly(packet):
            v,r=policy.mock_call(packet)
            r['usage']['cost_usd']=10
            return v,r
        w=self.worker(costly)
        w.call('T0001',self.packet)
        with self.assertRaisesRegex(c.Stop,'COST_LIMIT'):
            w.guard()

    def test_pair_and_individual_allowance(self):
        w=self.worker(cap=2)
        with self.assertRaisesRegex(c.Stop,'CALL_LIMIT'):
            w.guard(10)
        for i in (1,2):
            w.call('PROBE'+str(i),self.packet)
        with self.assertRaisesRegex(c.Stop,'CALL_LIMIT'):
            w.guard()
        self.assertEqual(len(c.read_ledger(self.root)),4)

    def test_tamper_detected(self):
        w=self.worker()
        w.call('T0001',self.packet)
        file=self.root/'ledger.jsonl'
        file.write_bytes(file.read_bytes().replace(b'T0001',b'T0002'))
        with self.assertRaisesRegex(c.Stop,'integrity'):
            c.read_ledger(self.root)

    def test_deadline_includes_idle_and_outer_timeout(self):
        w=self.worker()
        w.auth['deadline_utc']=(c.utc()+dt.timedelta(seconds=199)).isoformat()
        with self.assertRaisesRegex(c.Stop,'TIME_LIMIT'):
            w.guard()
        with self.assertRaises(c.Stop):
            c.auth(self.root,self.p,422,5,10,'fixture')

    def test_locks_are_exclusive_and_release_on_exit(self):
        with c.locked(self.root):
            self.assertTrue(c.busy(self.root))
            with self.assertRaises(c.Stop):
                with c.locked(self.root):
                    self.fail()
        self.assertFalse(c.busy(self.root))

    def test_invalid_answer_is_a_scientific_outcome(self):
        w=self.worker(lambda p: (None,{'error':'adapter_exit_or_response_limit','adapter_error':'DECISION_INVALID_JSON',
                                       'mock':True,'latency_s':0}),guard=False)
        w.call('T0001',self.packet)
        w.guard()
        self.assertEqual(c.resources(w.events)['unknown_cost'],1)

    def test_critical_and_repeated_transient_block(self):
        def error(reason):
            return lambda p:(None,{'error':'adapter_exit_or_response_limit','adapter_error':reason,'mock':True})
        w=self.worker(error('CLI_PROVIDER_ERROR'),guard=False)
        for i in range(3):
            w.call('T%04d'%i,self.packet)
        with self.assertRaisesRegex(c.Stop,'consecutive'):
            w.guard()
        other=self.root/'second'
        other.mkdir()
        (other/'protocol.sha256').write_text('b'*64+'\n')
        a=dict(self.auth,max_reported_usd=None)
        w=c.Worker(other,a,10,error('AUTH_REQUIRED'))
        w.call('T0001',self.packet)
        with self.assertRaisesRegex(c.Stop,'TRANSPORT_BLOCKED'):
            w.guard()

    def test_guarded_subprocess_and_both_encodings_offline(self):
        # A local executable simulates Claude Code. Its PATH is isolated to this test process.
        # No credentials, network client, or provider program participates.
        import sys
        kit=Path(os.environ['ME295_TEST_KIT'])
        runner,lock=policy.qualified_transport(kit)
        stub=self.root/'claude'
        stub.write_text('#!'+sys.executable+'\n'+"""import json,sys
expected=['-p','--output-format','json','--tools','','--strict-mcp-config','--mcp-config','{"mcpServers":{}}','--no-session-persistence','--disallowedTools','*','--max-turns','1','--safe-mode','--model','claude-opus-5-5','--system-prompt']
if sys.argv[1:] == ['auth','status']:
    print(json.dumps({'loggedIn':True}))
else:
    assert sys.argv[1:-1] == expected
    packet=json.load(sys.stdin)
    option=packet['choices'][0]
    answer=option['id'] if 'id' in option else option
    print(json.dumps({'subtype':'success','is_error':False,'num_turns':1,'permission_denials':[],'modelUsage':{'claude-opus-5-5':{}},'result':json.dumps(answer),'total_cost_usd':0,'usage':{}}))
""")
        stub.chmod(0o700)
        env={'PATH':str(self.root)+os.pathsep+str(Path(sys.executable).parent)+os.pathsep+'/usr/bin:/bin','HOME':str(self.root)}
        with mock.patch.dict(os.environ,env,clear=True):
            self.assertTrue(policy.check_auth(runner))
            for pkt,expected in policy.probe_packets():
                val,receipt=runner.model_turn(lock,pkt)
                self.assertEqual(c.canon(val),c.canon(expected))
                self.assertEqual(policy.safe_receipt(receipt)['model'],c.MODEL)

    def test_authorized_clock_is_bound_to_ledger(self):
        self.worker().call('PROBE1',self.packet)
        path=self.root/'authorization.json'
        changed=c.js(path)
        for k in ('started_utc','deadline_utc'):
            changed[k]=(dt.datetime.fromisoformat(changed[k])+dt.timedelta(days=1)).isoformat()
        path.write_bytes(c.canon(changed)+b'\n')
        with self.assertRaisesRegex(c.Stop,'integrity'):
            c.auth(self.root,self.p,422,6,10,'run')

    def test_incomplete_first_block_never_rebooked(self):
        import plan
        root=self.root/'fixture'
        kit=Path(os.environ['ME295_TEST_KIT'])
        p,rows,cases=plan.prepare_mock(root,kit,'core')
        cam_auth=c.auth(root,p,302,6,10,'fixture')
        c.qualify(root,p,cam_auth)
        slot=rows[0]
        orphan=c.make_worker(root,p,cam_auth,302)
        orphan.call(slot['slot_id'],self.packet)
        attempts=c.resources(c.read_ledger(root))['attempts']
        with self.assertRaisesRegex(c.Stop,'directory is missing'):
            c.research(root,p,rows,cases,cam_auth,302,resume=True)
        self.assertEqual(c.resources(c.read_ledger(root))['attempts'],attempts)
