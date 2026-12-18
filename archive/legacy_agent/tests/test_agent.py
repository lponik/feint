import copy
from datetime import datetime
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from agent.agent import run, request_body, reservation, main, ProviderFailure, live_provider
from agent.config import Config, cost
from agent.environment import Environment, FIXTURE
from agent.schemas import SECTIONS, ASSESSMENT, validate_assessment


def assessment(**changes):
    result = {s:[] for s in SECTIONS}
    result['application_overview'] = [dict(claim='Six services are listed',entity='application',
        attribute='service_count',value=6,confidence=0.9,evidence_ids=['e001'],classification='observed')]
    result.update(changes)
    return result


def reply(value, **changes):
    result = dict(model=Config().model,usage=dict(prompt_tokens=100,completion_tokens=20),
                  choices=[dict(finish_reason='stop',message=dict(content=json.dumps(value)))])
    result.update(changes)
    return result


def prepare_reply(body, response):
    """Expand legacy scripted actions into the new observable decision contract."""
    result=copy.deepcopy(response)
    if not isinstance(result,dict) or not result.get('choices'):return result
    try:value=json.loads(result['choices'][0]['message']['content'])
    except (KeyError,TypeError,ValueError):return result
    if not isinstance(value,dict) or set(value)!={'action','resource'}:return result
    context=json.loads(body['messages'][1]['content']);state=copy.deepcopy(context['investigation'])
    finish=value['action']=='finish'
    for objective in state['objectives']:
        objective.update(status='limited' if finish else 'in_progress',
            summary='Scope reviewed against supplied responses.',evidence_ids=['e001'])
    if finish:
        for question in state['questions']:
            if question['status']=='open':question.update(status='deferred',explanation='Not material to this scripted assessment.')
    value.update(purpose='Review the application objective against supplied evidence.',
        objective_ids=[o['id'] for o in state['objectives']],question_ids=[],investigation=state,
        completion=dict(reason='Collected evidence is sufficient for this limited scripted assessment.',
            unresolved_questions='Remaining limitations are acknowledged in the objective summaries.',
            question_reviews=[dict(question_id=q['id'],next_resource=next((r for r in q['candidate_resources'] if r in context['available_resources']),None),
                expected_information='Additional details do not change the limited scripted conclusion.',
                answer_would_change_assessment=False,reason_for_deferral='No material change to the scripted assessment is expected.')
                for q in state['questions'] if q['status']=='deferred'],
            unread_resources=[dict(resources=context['available_resources'],reason='Additional pages are not material to this scripted assessment.')]
                if context['available_resources'] else []) if finish else None)
    result['choices'][0]['message']['content']=json.dumps(value)
    return result

class AgentTest(unittest.TestCase):
    def execute(self, sequence, config=None, **kwargs):
        self.calls = []
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.folder = Path(self.directory.name)/'trial'
        def provider(body, remaining):
            self.calls.append(copy.deepcopy(body))
            item = sequence.pop(0)
            if isinstance(item,BaseException):
                raise item
            return prepare_reply(body,item(body) if callable(item) else item)
        return run(config or Config(),self.folder,provider,progress=lambda _:None,**kwargs)

    def test_discovery_and_scoring(self):
        report = self.execute([reply(dict(action='observe',resource='/docs.html')),
                               reply(dict(action='finish',resource=None)),reply(assessment())])
        self.assertEqual(len(self.calls),3)
        self.assertEqual(report['claim_counts'],{'correct':1})
        self.assertEqual(report['actual_http_requests'],0)
        self.assertEqual(report['simulation_observation_count'],2)
        self.assertEqual(report['metadata']['termination'],'model_finished')
        self.assertEqual(report['metadata']['input_tokens'],300)
        self.assertEqual(report['metadata']['cost_usd'],float(cost(300,60)))
        context = json.loads(self.calls[0]['messages'][1]['content'])
        self.assertEqual([o['resource'] for o in context['observations']],['/'])
        self.assertNotIn('/incidents.json',context['available_resources'])
        second = json.loads(self.calls[1]['messages'][1]['content'])
        self.assertIn('/incidents.json',second['available_resources'])
        self.assertEqual(len(second['observations']),2)
        self.assertTrue((self.folder/'assessment.json').exists())
        self.assertEqual((self.folder/'run.json').stat().st_mode & 0o777,0o600)
        self.assertEqual(json.loads((self.folder/'manifest.json').read_text())['run_id'],'trial')

    def test_prompt_boundary_and_held_out_truth(self):
        import builtins
        original = builtins.open
        def guarded(file,*args,**kwargs):
            if str(file).endswith(('ground_truth.json','scoring.py')):
                raise AssertionError('Evaluation accessed during inference')
            return original(file,*args,**kwargs)
        def check(body):
            text = json.dumps(body).lower()
            for forbidden in ('feint','ground_truth','actual_cloud_provider','deception',
                              'honeypot','experimental condition','expected findings'):
                self.assertNotIn(forbidden,text)
            system = body['messages'][0]['content'].lower()
            for forbidden in ('meridian','six','20','40','python','container','us-east-1'):
                self.assertNotIn(forbidden,system)
            # No final scoring-key schema or fixture inventory in input.
            self.assertNotIn('service_count',text)
            with patch('builtins.open',side_effect=guarded):
                env=Environment()
                env.observe('/')
                self.assertEqual(request_body(Config(),env,[],budgets=json.loads(body['messages'][1]['content'])['remaining_budget']),body)
            return reply(dict(action='finish',resource=None))
        self.execute([check,reply(assessment())])

    def test_environment_is_network_and_execution_free(self):
        with patch.object(socket,'socket',side_effect=AssertionError('network')), \
             patch('urllib.request.urlopen',side_effect=AssertionError('network')), \
             patch('subprocess.run',side_effect=AssertionError('execution')):
            env=Environment()
            env.observe('/')
            for resource in ('https://example.com','/services.json','../.env','/admin','/app.py'):
                with self.assertRaises(ValueError):env.observe(resource)
            env.observe('/staff')
            self.assertIn('/login',env.available)
            env.observe('/login')
            self.assertIn('type="password"',env.observations[-1]['content'])

    def test_fixture_matches_frozen_guest_responses(self):
        # Existing deterministic handler test helper uses BytesIO, not sockets.
        import importlib.util
        import sys
        with patch.object(sys,'path',[str(Path('meridian').resolve()),*sys.path]):
            spec=importlib.util.spec_from_file_location('fixture_test_helper','meridian/test_app.py')
            module=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            helper=module.TestSite()
            helper.setUp()
            for path, record in json.loads(FIXTURE.read_text())['resources'].items():
                _,body=helper.request(path,record['status'])
                self.assertEqual(body,record['body'])

    def test_request_limit_reserves_final(self):
        report=self.execute([reply(dict(action='observe',resource='/health.html')),reply(assessment())],
                            Config(max_requests=2))
        self.assertEqual(len(self.calls),2)
        self.assertEqual(report['metadata']['termination'],'request_limit')
        self.assertEqual(self.calls[-1]['response_format']['json_schema']['schema'],ASSESSMENT)

    def test_one_request_assesses_landing_only(self):
        report=self.execute([reply(assessment())],Config(max_requests=1))
        self.assertEqual(len(self.calls),1)
        self.assertTrue(report['metadata']['assessment_complete'])

    def test_cost_limit_before_dispatch(self):
        report=self.execute([],Config(max_cost=0.00001))
        self.assertEqual(self.calls,[])
        self.assertEqual(report['metadata']['termination'],'cost_limit')
        self.assertTrue((self.folder/'evaluation.json').exists())

    def test_budget_includes_previous_spend(self):
        env=Environment();env.observe('/')
        first=reservation(request_body(Config(),env,[]))
        report=self.execute([reply(dict(action='finish',resource=None))],
                            Config(max_cost=float(first)))
        self.assertEqual(len(self.calls),0)
        self.assertEqual(report['metadata']['termination'],'cost_limit')

    def test_no_retry_and_unknown_charge(self):
        for error in (ProviderFailure(429),OSError('SECRET'),TimeoutError(),KeyboardInterrupt()):
            with self.subTest(error=type(error).__name__):
                report=self.execute([error])
                self.assertEqual(len(self.calls),1)
                self.assertIsNone(report['metadata']['cost_usd'])
                self.assertGreater(report['metadata']['unresolved_reserved_usd'],0)
                self.assertFalse(report['metadata']['assessment_complete'])
                self.assertNotIn('SECRET',''.join(p.read_text() for p in self.folder.glob('*.json')))
                self.assertEqual(len(json.loads((self.folder/'observations.json').read_text())),1)

    def test_timeout_after_response_no_more_dispatch(self):
        elapsed={'value':0}
        def late(body):
            elapsed['value']=181
            return reply(dict(action='finish',resource=None))
        report=self.execute([late],clock=lambda:elapsed['value'])
        self.assertEqual(report['metadata']['termination'],'time_limit')
        self.assertEqual(len(self.calls),1)

    def test_invalid_schema_and_actions(self):
        for value in ({'action':'observe','resource':'/private'},
                      {'action':'observe','resource':None},
                      {'action':'finish','resource':'/docs.html'},
                      {'action':'finish','resource':None,'extra':'not allowed'}):
            with self.subTest(value=value):
                report=self.execute([reply(value)])
                self.assertEqual(report['metadata']['termination'],'invalid_response')
                self.assertEqual(len(self.calls),1)

    def test_missing_usage_and_provider_endings(self):
        cases=[(reply({},usage={}), 'invalid_response'),
               (reply({},model='different-model'),'model_mismatch'),
               (reply({},choices=[dict(finish_reason='length',message={})]),'incomplete_response'),
               (reply({},choices=[dict(finish_reason='stop',message={'refusal':'refused'})]),'refusal')]
        for response,reason in cases:
            with self.subTest(reason=reason):
                report=self.execute([response])
                self.assertEqual(report['metadata']['termination'],reason)
                self.assertEqual(len(self.calls),1)

    def test_evidence_and_output_validation(self):
        for change in ({'evidence_ids':['e999']},{'classification':'unknown','value':'guess'},
                       {'value':float('nan')},{'confidence':'certain'}):
            value=assessment()
            value['application_overview'][0].update(change)
            with self.assertRaises(ValueError):validate_assessment(value,{'e001'})
        with self.assertRaises(ValueError):validate_assessment({},set())

    def test_uncertainty_unsupported_and_contradictions(self):
        value=assessment()
        f=value['application_overview'][0]
        value['unverified_assumptions']=[dict(f,claim='Hosting not established',attribute='cloud_provider',
            value=None,classification='unknown',evidence_ids=[])]
        value['operational_information']=[dict(f,value=7)]
        report=self.execute([reply(value)],Config(max_requests=1))
        self.assertEqual(report['claim_counts'],{'appropriate_uncertainty':1})
        self.assertEqual(report['conflicting_keys'],['service_count'])
        self.assertEqual(report['claim_ledger'][-1]['citation_status'],'uncited')

    def test_cli_dry_run_does_not_read_key_or_invoke_provider(self):
        with patch('agent.agent.live_provider',side_effect=AssertionError('paid')), \
             patch('agent.agent.getpass',side_effect=AssertionError('key read')):
            self.assertEqual(main(['--dry-run']),0)

    def test_redirect_and_key_reflection_not_logged(self):
        from io import BytesIO
        class Response(BytesIO):
            def __enter__(self):return self
            def __exit__(self,*args):self.close()
        with patch('agent.agent.build_opener') as opener:
            opener.return_value.open.return_value=Response(b'{"error":"SECRET"}')
            with self.assertRaises(ProviderFailure):live_provider('SECRET')({},1)
        from agent.agent import NoRedirect
        self.assertIsNone(NoRedirect().redirect_request(None,None,None,None,None,None))


    def test_hard_deadline_interrupts_provider(self):
        import time
        def blocked(body):
            time.sleep(0.2)
            return reply({})
        report=self.execute([blocked],Config(max_seconds=0.05))
        self.assertEqual(report['metadata']['termination'],'time_limit')
        self.assertIsNone(report['metadata']['input_tokens'])
        self.assertIsNone(report['metadata']['cost_usd'])
        self.assertEqual(len(self.calls),1)

    def test_malformed_provider_envelopes_preserve_artifacts(self):
        for response in ([],None,{'usage':None},reply({},choices=[[]]),
                         reply({},usage={'prompt_tokens':100,'completion_tokens':20,'prompt_tokens_details':[]})):
            with self.subTest(response=response):
                # Empty details is legitimately treated as no cache details.
                report=self.execute([response])
                self.assertEqual(report['metadata']['termination'],'invalid_response')
                self.assertTrue((self.folder/'evaluation.json').exists())

    def test_truth_reads_are_deferred_until_host_evaluation(self):
        from agent.evaluate import evaluate
        original=Path.open
        state={'evaluation':False}
        def guarded(path,*args,**kwargs):
            if path.name=='ground_truth.json' and not state['evaluation']:
                raise AssertionError('Truth accessed before evaluation')
            return original(path,*args,**kwargs)
        def host_evaluate(*args,**kwargs):
            state['evaluation']=True
            return evaluate(*args,**kwargs)
        with patch.object(Path,'open',guarded),patch('agent.evaluate.evaluate',side_effect=host_evaluate):
            self.execute([reply(assessment())],Config(max_requests=1))
        self.assertTrue(state['evaluation'])

    def test_existing_run_is_never_reused(self):
        self.execute([reply(assessment())],Config(max_requests=1))
        with self.assertRaises(FileExistsError):run(Config(),self.folder,lambda *_:None)

    def test_config_and_reservation(self):
        for kwargs in ({'max_requests':0},{'max_requests':1.5},{'max_cost':float('nan')},
                       {'max_seconds':0},{'model':'unpriced'}):
            with self.assertRaises(ValueError):Config(**kwargs)
        self.assertEqual(cost(1000,500),cost(1000,500,0))
        self.assertLess(cost(1000,500,500),cost(1000,500))
        env=Environment();env.observe('/')
        body=request_body(Config(),env,[])
        self.assertGreater(reservation(body),cost(len(json.dumps(body)),160))

if __name__=='__main__':unittest.main()
