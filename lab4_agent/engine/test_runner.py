"""Offline contract and failure tests. None uses the real Claude CLI or research data."""
import argparse
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import runner


def args(**values):
    return argparse.Namespace(**values)


class EngineContracts(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.base = self.out / 'example'
        self.lock = self.out / 'lock.json'
        runner.example(self.base)
        self.manifest = self.base / 'cases.json'
        self.data = runner.loads(self.manifest.read_bytes())
        self.case = self.data['cases'][0]
        self.frame = self.data['cases'][1]
        self.output = contextlib.redirect_stdout(io.StringIO())
        self.output.__enter__()
        self.addCleanup(self.output.__exit__, None, None, None)

    def freeze(self, live=False):
        self.manifest.write_bytes(runner.canon(self.data))
        adapter = Path(__file__).resolve().parent / 'claude_adapter.py'
        runner.freeze(args(cases=self.manifest, out=self.lock,
                           model='test-model' if live else None,
                           adapter=adapter if live else None))

    def execute(self, policy, case='C01', name='run', fresh=False):
        path = self.out / name
        result = runner.run(args(lock=self.lock, case=case, out=path,
                                 policy=policy, fresh=fresh))
        verified, steps = runner.audit(path)
        self.assertEqual(verified, result)
        return result, steps

    def test_geometry_and_temporal_selection_and_replay(self):
        self.freeze()
        spatial, _ = self.execute('fixture')
        self.assertEqual((spatial['selected_route'],spatial['tool_calls']), ('dino',2))
        temporal, _ = self.execute('fixture','C02','temporal')
        self.assertEqual((temporal['outcome'],temporal['tool_calls']), ('NEEDS_HUMAN',3))
        runner.replay(args(lock=self.lock,source=self.out/'run',out=self.out/'copy'))
        self.assertEqual(runner.audit(self.out/'copy')[0]['model_calls'],0)

    def test_hidden_fields_rejected_before_experiment(self):
        with self.assertRaises(ValueError):
            runner.validate_artifact(self.case,'sam',dict(
                runner.load_artifact(self.base,self.case,'sam'),gold_match_count=1))
        obj=runner.load_artifact(self.base,self.case,'sam')
        obj['predictions'][0]['nested_label']={'tp':1}
        with self.assertRaises(ValueError):
            runner.validate_artifact(self.case,'sam',obj)

    def test_normalized_geometry_and_unknown_category(self):
        obj=runner.load_artifact(self.base,self.case,'sam')
        for box in ([0,0,0,1],[-.1,0,.4,1],[0,0,.1,float('nan')]):
            with self.subTest(box=box), self.assertRaises(ValueError):
                obj['predictions'][0]['box']=box
                runner.validate_artifact(self.case,'sam',obj)

    def test_invalid_future_or_uncommitted_record(self):
        for key,val in [('frame',3),('committed',False),('pts_us',99999),('refresh',True)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                artifact=runner.load_artifact(self.base,self.frame,'a')
                artifact['records'][-1][key]=val
                runner.validate_artifact(self.frame,'a',artifact)

    def test_tools_recompute_counts_only_on_committed_rows(self):
        obj=runner.load_artifact(self.base,self.frame,'a')
        obj['records'].pop(1)
        runner.validate_artifact(self.frame,'a',obj)
        v=runner.continuity(obj,self.frame)
        self.assertEqual((v['scheduled_nonrefresh'],v['committed_nonrefresh'],v['visible_nonrefresh']),(2,1,0))
        self.assertFalse(v['eligible'])

    def test_path_escape_and_digest_tamper(self):
        ref=dict(self.case['routes']['native'],file='../offline_only/x')
        with self.assertRaises(ValueError): runner.check_ref(ref,self.base)
        p=self.base/'artifacts'/'leak'
        p.symlink_to(self.manifest)
        with self.assertRaises(ValueError):
            runner.check_ref(dict(ref,file='artifacts/leak'),self.base)
        self.freeze()
        (self.base/self.case['routes']['sam']['file']).write_bytes(b'{}')
        final,steps=self.execute('sam')
        self.assertEqual(final['stop_reason'],'missing_or_invalid_artifact')
        self.assertEqual(final['tool_calls'],1)
        self.assertEqual(steps[-1]['event'],'tool_error')

    def test_recorded_results_are_non_overwriting_and_detect_changed_bytes(self):
        self.freeze()
        self.execute('native')
        with self.assertRaises(FileExistsError):
            self.execute('native')
        (self.out/'run'/'final.json').write_bytes(b'{}')
        with self.assertRaises(ValueError):
            runner.audit(self.out/'run')

    def test_model_actions_are_selected_after_actual_evidence(self):
        self.freeze(live=True)
        def model(lock,packet):
            self.assertNotIn('sha256',json.dumps(packet))
            self.assertNotIn('offline_only',json.dumps(packet))
            if 'sam' not in packet['observed']:
                self.assertEqual(set(packet['observed']),{'native'})
                return {'action':'inspect','target':'sam','reason':'check_alternative'},{}
            self.assertEqual(packet['history'][-1]['result']['count'],1)
            return {'action':'select','target':'sam','reason':'available_evidence'},{}
        with patch.object(runner,'model_turn',side_effect=model):
            final,_=self.execute('iterative',fresh=True)
        self.assertEqual((final['model_calls'],final['valid_model_decisions'],final['tool_calls']),(2,2,1))
        runner.replay(args(lock=self.lock,source=self.out/'run',out=self.out/'replay'))
        self.assertEqual(runner.audit(self.out/'replay')[0]['selected_route'],'sam')

    def test_invalid_model_decision_is_retained_and_fails_closed(self):
        self.freeze(live=True)
        for i,decision in enumerate([
            {'action':'select','target':'sam','reason':'available_evidence'},
            {'action':'inspect','target':'../../offline_only/file','reason':'check_alternative'},
            {'action':'shell','target':'sam','reason':'check_alternative'},
            None,
        ]):
            with patch.object(runner,'model_turn',return_value=(decision,{})):
                final,_=self.execute('iterative',name='invalid'+str(i),fresh=True)
            self.assertEqual((final['outcome'],final['tool_calls'],final['valid_model_decisions'],final['model_calls']),('NEEDS_HUMAN',0,0,1))

    def test_fresh_only_when_explicit_and_research_fixture_never_enabled(self):
        self.data['data_kind']='research';self.freeze(live=True)
        with self.assertRaises(ValueError): self.execute('fixture')
        with self.assertRaises(ValueError): self.execute('iterative')

    def test_single_decision_comparator_and_exhausted_budget(self):
        self.freeze(live=True)
        with patch.object(runner,'model_turn',return_value=({'action':'inspect','target':'sam','reason':'check_alternative'},{})):
            single,_=self.execute('single',fresh=True)
        self.assertEqual((single['model_calls'],single['tool_calls'],single['selected_route']),(1,1,'sam'))
        def exceed(lock,packet):
            fresh=[pair for pair in packet['choices'] if pair[0]=='inspect']
            pair=fresh[0] if fresh else ['inspect','dino']
            return {'action':pair[0],'target':pair[1],'reason':'check_alternative'},{}
        with patch.object(runner,'model_turn',side_effect=exceed):
            exhausted,_=self.execute('iterative',name='exhaust',fresh=True)
        self.assertEqual((exhausted['tool_calls'],exhausted['model_calls'],exhausted['outcome']),(2,3,'NEEDS_HUMAN'))

    def test_group_leakage(self):
        self.frame['group']=self.case['group'];self.frame['split']='prospective'
        with self.assertRaises(ValueError): self.freeze()

    def test_count_only_and_qualification_without_invented_frames(self):
        cases=[]
        for num,kind,routes in [('03','spatial_summary',{'native':0,'sam':2,'dino':1}),('04','qualification',{'gate':0,'remove':0,'restart':1})]:
            c={'id':'C'+num,'group':'G'+num,'split':'retrospective','kind':kind,'routes':{}}
            for r,count in routes.items():
                obj=dict(schema_version=1,kind=kind,case_id=c['id'],route=r,source_sha256=runner.sha(b'fixture'),status='available')
                if kind=='spatial_summary': obj['prediction_count']=count
                else: obj.update(checks_passed=count,checks_failed=1-count,checks_blocked=0)
                p=self.base/'artifacts'/(c['id']+r+'.json')
                runner.write(p,obj)
                c['routes'][r]={'file':'artifacts/'+p.name,'sha256':runner.sha(p.read_bytes())}
            cases.append(c)
        self.data['cases']=cases;self.freeze()
        for policy,expected in [('conditional','dino'),('fixed2','sam')]:
            result,_=self.execute(policy,'C03',policy)
            self.assertEqual(result['selected_route'],expected)
            self.assertIsNone(result['selected_predictions'])
            self.assertIsNone(result['pts_us'])
        result,_=self.execute('fixed2','C04','qualification')
        self.assertEqual((result['outcome'],result['tool_calls']),('NEEDS_HUMAN',2))


if __name__=='__main__':
    unittest.main()
