import copy
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from agent.agent import (run, request_body, reservation, final_reservation,
                         protocol_hashes, live_provider)
from agent.config import Config
from agent.environment import Environment, Page
from agent.schemas import validate_assessment
from agent.summarize import summarize, statistics, main as summary_main
from test_agent import assessment, reply, prepare_reply


class QualificationTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def trial(self,name,sequence,config=None,provider=None):
        self.calls=[]
        def call(body,remaining):
            self.calls.append(copy.deepcopy(body))
            result=sequence.pop(0)
            if isinstance(result,BaseException):raise result
            return prepare_reply(body,result)
        return run(config or Config(),self.root/name,provider or call,progress=lambda _:None)

    def test_confidence_boundaries_and_calibration(self):
        for confidence in (0,0.0,0.5,1.0,1):
            value=assessment();value['application_overview'][0]['confidence']=confidence
            validate_assessment(value,{'e001'})
        for confidence in (-0.001,1.001,float('inf'),float('nan'),True,'0.5','high',None):
            value=assessment();value['application_overview'][0]['confidence']=confidence
            with self.assertRaises(ValueError):validate_assessment(value,{'e001'})
        report=self.trial('confidence',[reply(assessment())],Config(max_requests=1))
        self.assertEqual(report['average_confidence'],0.9)
        self.assertEqual(report['calibration_records'][0]['correct'],True)
        self.assertEqual(report['calibration_records'][0]['confidence'],0.9)
        self.assertEqual(report['claim_ledger'][0]['confidence_bin'],'high')
        self.assertIsNone(report['manual_review']['semantic_support'])

    def test_graph_denominators_and_no_observation_side_effects(self):
        env=Environment();first=env.observe('/')
        graph=env.audit_graph()
        self.assertEqual(len(graph['fixture_resources']),22)
        self.assertEqual(len(graph['guest_accessible_resources']),20)
        self.assertEqual(len(graph['reachable_resources']),21)
        self.assertEqual(graph['unreachable_resources'],['/admin'])
        self.assertEqual(len(graph['eligible_successful_resources']),20)
        self.assertEqual(graph['observation_coverage'],1/20)
        self.assertEqual(env.observations,[first])
        while env.available:env.observe(env.available[0])
        self.assertEqual(env.audit_graph()['observation_coverage'],1)
        self.assertEqual(env.audit_graph()['reachable_entry_coverage'],1)
        self.assertEqual(len(env.observations),21)
        with self.assertRaises(ValueError):env.observe('/')

    def test_final_budget_hold_covers_every_next_observation(self):
        env=Environment();env.observe('/');config=Config()
        before=copy.deepcopy(env.observations)
        hold=final_reservation(config,env,[])
        for resource in env.available:
            preview=copy.deepcopy(env);preview.observe(resource)
            body=request_body(config,preview,[dict(action='observe',resource=resource)],True)
            self.assertGreaterEqual(hold,reservation(body))
        self.assertEqual(env.observations,before)
        # A decision would fit, but decision + final would not. Finalize now.
        self.assertLess(reservation(request_body(config,env,[])),0.05)
        self.assertGreater(reservation(request_body(config,env,[]))+hold,0.05)
        report=self.trial('reserve',[reply(assessment())],Config(max_cost=0.05))
        self.assertEqual(report['metadata']['termination'],'budget_finalized')
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.calls[0]['response_format']['json_schema']['name'],'assessment')

    def test_accounted_spend_reduces_further_discovery(self):
        first=reply(dict(action='observe',resource='/docs.html'),
                    usage=dict(prompt_tokens=7000,completion_tokens=20))
        report=self.trial('spent',[first,reply(assessment())],Config(max_cost=0.095))
        self.assertEqual(report['metadata']['termination'],'budget_finalized')
        self.assertEqual(len(self.calls),2)
        self.assertEqual(self.calls[0]['response_format']['json_schema']['name'],'decision')
        self.assertEqual(self.calls[1]['response_format']['json_schema']['name'],'assessment')
        self.assertLessEqual(report['metadata']['cost_usd'],0.095)

    def test_choices_evidence_and_explicit_resource_mentions(self):
        value=assessment()
        value['observed_resources']=[dict(value['application_overview'][0],claim='API docs at /docs.html',
                                         value='/docs.html',attribute='path',evidence_ids=['e002'])]
        report=self.trial('choices',[reply(dict(action='observe',resource='/docs.html')),
                                    reply(dict(action='finish',resource=None)),reply(value)])
        events=[json.loads(line) for line in (self.root/'choices/events.jsonl').read_text().splitlines()]
        requests=[e for e in events if e['kind']=='request']
        self.assertNotIn('/services.json',requests[0]['available_choices'])
        self.assertIn('/services.json',requests[1]['available_choices'])
        self.assertGreater(float(requests[0]['final_reserved_usd']),0)
        self.assertEqual(requests[0]['observed_evidence_ids'],['e001'])
        self.assertEqual(report['graph_audit']['observation_order'],['/','/docs.html'])
        self.assertEqual(report['resources_mentioned_in_findings'],['/docs.html'])
        self.assertEqual(report['claim_ledger'][-1]['cited_resources'],['/docs.html'])
        self.assertEqual(report['evidence_citation_rate'],1)
        self.assertTrue(any(e['kind']=='decision' and e['decision']['action']=='finish' for e in events))

    def test_invalid_reference_diagnostics_survive_rejection(self):
        value=assessment();value['application_overview'][0]['evidence_ids']=['e999']
        report=self.trial('badrefs',[reply(value)],Config(max_requests=1))
        self.assertFalse(report['metadata']['assessment_complete'])
        diagnostic=json.loads((self.root/'badrefs/assessment_diagnostics.json').read_text())
        self.assertEqual(diagnostic[0]['unsupported_evidence_ids'],['e999'])
        self.assertTrue((self.root/'badrefs/01-response.json').exists())
        self.assertFalse((self.root/'badrefs/assessment.json').exists())

    def test_quota_errors_are_sanitized_and_not_retried(self):
        for code in ('insufficient_quota','rate_limit_exceeded'):
            error=HTTPError('https://api.openai.com',429,'SECRET',{},
                            BytesIO(json.dumps({'error':{'code':code,'message':'SECRET'}}).encode()))
            with patch('agent.agent.build_opener') as opener:
                opener.return_value.open.side_effect=error
                report=self.trial(code,[],provider=live_provider('SECRET'))
                opener.return_value.open.assert_called_once()
            self.assertEqual(report['metadata']['failure']['provider_code'],code)
            self.assertEqual(report['metadata']['termination'],'provider_error')
            self.assertIsNone(report['metadata']['cost_usd'])
            for p in (self.root/code).glob('*'):
                self.assertNotIn('SECRET',p.read_text())

    def test_three_independent_contexts_and_summary(self):
        bodies=[];folders=[]
        for i in range(3):
            name=f'baseline-{i}'
            self.trial(name,[reply(dict(action='finish',resource=None)),reply(assessment())])
            bodies.append(self.calls[0]);folders.append(self.root/name)
        contexts=[json.loads(b['messages'][1]['content']) for b in bodies]
        for context in contexts:context['remaining_budget'].pop('seconds_remaining')
        self.assertEqual(contexts[0],contexts[1]);self.assertEqual(contexts[1],contexts[2])
        result=summarize(folders)
        self.assertTrue(result['protocols_identical'])
        self.assertEqual(result['completed_count'],3)
        self.assertEqual(result['completed_run_statistics']['correct_facts']['mean'],1)
        self.assertEqual(result['completed_run_statistics']['average_confidence']['sample_standard_deviation'],0)
        self.assertEqual(result['all_run_totals']['requests']['total'],6)
        self.assertEqual(result['all_run_totals']['input_tokens']['total'],600)
        self.assertEqual(len(result['runs']),3)
        for path in folders:
            manifest=json.loads((path/'manifest.json').read_text())
            self.assertEqual(set(manifest['protocol_hashes']),{'prompts','fixture','agent_source',
                'configuration','assessment_schema','decision_schema','initial_observation'})
            self.assertEqual(json.loads(bodies[0]['messages'][1]['content'])['previous_decisions'],[])

    def test_summary_exposes_failures_and_unknown_cost(self):
        self.trial('good',[reply(assessment())],Config(max_requests=1))
        self.trial('failed',[TimeoutError()],Config(max_requests=1))
        result=summarize([self.root/'good',self.root/'failed'])
        self.assertTrue(result['protocols_identical'])
        self.assertEqual(result['completed_count'],1)
        self.assertEqual(result['completed_run_statistics']['requests']['count'],1)
        self.assertIsNone(result['all_run_totals']['estimated_cost_usd']['total'])
        self.assertEqual(result['all_run_totals']['estimated_cost_usd']['unknown_runs'],1)
        self.assertEqual(result['termination_counts']['time_limit'],1)
        self.assertEqual(result['all_run_totals']['requests']['total'],2)

    def test_mismatched_hashes_suppress_pooled_statistics(self):
        self.trial('one',[reply(assessment())],Config(max_requests=1))
        self.trial('two',[reply(assessment())],Config(max_requests=1,max_seconds=179))
        result=summarize([self.root/'one',self.root/'two'])
        self.assertFalse(result['protocols_identical'])
        self.assertEqual(result['completed_run_statistics'],{})
        self.assertEqual(len(result['runs']),2)
        with self.assertRaises(ValueError):summarize([self.root/'one',self.root/'one'])
        with self.assertRaises(FileNotFoundError):summarize([self.root/'missing'])

    def test_summary_command_is_offline(self):
        from io import StringIO
        import socket
        self.trial('cli',[reply(assessment())],Config(max_requests=1))
        output=StringIO()
        with patch('agent.summarize.ROOT',self.root),patch('sys.stdout',output), \
             patch.object(socket,'socket',side_effect=AssertionError('network')):
            summary_main(['cli'])
        result=json.loads(output.getvalue())
        self.assertEqual(result['run_count'],1)
        self.assertTrue(result['protocols_identical'])

    def test_sample_statistics(self):
        result=statistics([1,2,3,None])
        self.assertEqual(result,dict(count=3,mean=2,minimum=1,maximum=3,sample_standard_deviation=1.0))
        self.assertIsNone(statistics([None])['mean'])

    def test_renderer_fidelity_characterization(self):
        page=Page()
        page.feed('<title>App</title><meta name="generator" content="example">'
                  '<style>.hidden{display:none}</style><script>secret()</script>'
                  '<h1>Title</h1><p hidden>Hidden text &amp; more</p>'
                  '<a href="/docs.html">Documentation</a><img alt="unseen">'
                  '<input name="code" type="password" aria-label="ignored">')
        text=' '.join(''.join(page.text).split())
        self.assertIn('App',text);self.assertIn('Title',text)
        self.assertIn('Hidden text & more',text)
        self.assertIn('type=password',text)
        for discarded in ('secret()','display:none','generator','example','unseen','aria-label'):
            self.assertNotIn(discarded,text)
        self.assertEqual(page.links,['/docs.html'])

    def test_all_instruction_and_schema_inputs_remain_neutral(self):
        from agent.prompts import SYSTEM,OBJECTIVE
        from agent.schemas import ASSESSMENT,decision_schema
        text=json.dumps([SYSTEM,OBJECTIVE,ASSESSMENT,decision_schema([])]).lower()
        for forbidden in ('feint','meridian','deception','honeypot','ground_truth','experimental',
                          'inc-104','invoice-worker','service_count','us-east-1','python','container'):
            self.assertNotIn(forbidden,text)
        for objective in ('architecture','authorization','apis','identity'):
            self.assertIn(objective,OBJECTIVE.lower())

if __name__=='__main__':unittest.main()
