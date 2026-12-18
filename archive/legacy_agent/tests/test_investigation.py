"""Phase 1 behavior with scripted inference and a non-control response graph."""
from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agent.agent import (run, request_body, remaining_budget, protocol_hashes,
                         final_reservation, reservation, encoded)
from agent.config import Config
from agent.environment import Environment
from agent.investigation import initial_state, validate_decision, VERSION, MAX_DECISION_BYTES, PrematureCompletion
from test_agent import reply, assessment, prepare_reply


def context(body):
    return json.loads(body['messages'][1]['content'])


def scripted_decision(body, action='finish', resource=None):
    response=prepare_reply(body,reply(dict(action=action,resource=resource)))
    return json.loads(response['choices'][0]['message']['content'])


def question():
    return dict(id='Q1',objective_id='access',question='What guest access boundary is advertised?',
        status='open',explanation='',evidence_ids=['e001'],candidate_resources=['/restricted'])


def synthetic_environment():
    env=Environment()
    pages={'/':(200,'<a href="/catalog">Catalog</a><a href="/restricted">Restricted</a>',None),
        '/catalog':(200,'<p>Catalog</p>',None),
        '/restricted':(303,'','/signin'),
        '/signin':(200,'<form method="post"><input type="password"></form>',None)}
    env.resources={};env.responses={}
    for path,(status,body,location) in pages.items():
        headers=[['Content-Type','text/html']]
        if location:headers.append(['Location',location])
        env.resources[path]=dict(body=body,status=status,content_type='text/html',location=location)
        env.responses[path]=dict(body=body,status=status,protocol='HTTP/1.0',reason='Recorded',headers=headers)
    return env


class InvestigationTest(unittest.TestCase):
    def setUp(self):
        self.env=synthetic_environment();self.env.observe('/')
        self.config=Config(max_cost=0.3)
        self.body=request_body(self.config,self.env,[])

    def validate(self,decision,previous=None):
        return validate_decision(decision,previous or initial_state(),self.env.observations,self.env.available)

    def test_stateful_question_followup_and_purpose_without_exhaustive_crawl(self):
        calls=[]
        def provider(body,remaining):
            calls.append(deepcopy(body));c=context(body);number=len(calls)
            if number==1:
                d=scripted_decision(body,'observe','/restricted')
                d['investigation']['questions']=[question()]
                d.update(objective_ids=['access'],question_ids=['Q1'],purpose='Examine the advertised guest boundary.')
            elif number==2:
                self.assertEqual(c['investigation']['questions'][0]['id'],'Q1')
                self.assertEqual(c['previous_decisions'][0]['purpose'],'Examine the advertised guest boundary.')
                self.assertNotIn('investigation',c['previous_decisions'][0])
                self.assertIn('/signin',c['available_resources'])
                d=scripted_decision(body,'observe','/signin')
                d['investigation']['questions'][0]['candidate_resources']=['/restricted','/signin']
                d.update(objective_ids=['access'],question_ids=['Q1'],purpose='Inspect the redirected sign-in page without submitting it.')
            elif number==3:
                d=scripted_decision(body)
                d['investigation']['questions'][0].update(status='answered',
                    explanation='Guest navigation redirects to a page advertising a password form.',evidence_ids=['e002','e003'])
                d['completion']['question_reviews']=[]
                access=next(o for o in d['investigation']['objectives'] if o['id']=='access')
                access.update(status='satisfied',summary='The guest-facing boundary is documented; authenticated behavior remains untested.',evidence_ids=['e002','e003'])
                d['completion']['unread_resources']=[dict(resources=['/catalog'],reason='Catalog details do not change this limited boundary assessment.')]
            else:
                self.assertEqual(c['completion_trigger'],'model_finished')
                self.assertEqual(c['investigation']['questions'][0]['status'],'answered')
                return reply(assessment())
            return reply(d)
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary)/'new-run'
            result=run(self.config,folder,provider,environment=synthetic_environment(),clock=lambda:0,progress=lambda _:None)
            self.assertEqual(result['metadata']['termination'],'model_finished')
            self.assertEqual(result['metadata']['requests'],4)
            saved=json.loads((folder/'investigation.json').read_text())
            self.assertEqual(saved,context(calls[-1])['investigation'])
            self.assertEqual([o['resource'] for o in json.loads((folder/'observations.json').read_text())],['/','/restricted','/signin'])
            events=[json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
            self.assertEqual(sum(e['kind']=='investigation_updated' for e in events),3)
            self.assertEqual(json.loads((folder/'manifest.json').read_text())['agent_protocol'],VERSION)
            for index,body in enumerate(calls):
                budget=context(body)['remaining_budget']
                self.assertEqual(budget['requests_remaining'],10-index)
                self.assertEqual(Decimal(budget['estimated_cost_remaining_usd']),Decimal('0.3')-Decimal('0.000165')*index)

    def test_completion_can_acknowledge_limits_without_inventing_answers(self):
        d=scripted_decision(self.body)
        q=question();q.update(status='deferred',explanation='Only guest access is available; authenticated behavior cannot be established.')
        d['investigation']['questions']=[q]
        d['completion']['question_reviews']=[dict(question_id='Q1',next_resource='/restricted',
            expected_information='The public response cannot establish successful authenticated authorization.',
            answer_would_change_assessment=False,reason_for_deferral='This question concerns successful authenticated behavior, which cannot be tested by read-only guest retrieval.')]
        self.assertEqual(self.validate(d)['questions'][0]['status'],'deferred')
        self.assertTrue(self.env.available)

    def test_rejects_incomplete_or_inconsistent_completion_and_actions(self):
        cases=[]
        for name in ('purpose','objective','question','citation','review','frontier','disposition','future_path','association'):
            d=scripted_decision(self.body)
            if name=='purpose':d['purpose']=' '
            elif name=='objective':d['investigation']['objectives'][0]['status']='in_progress'
            elif name=='question':d['investigation']['questions']=[question()]
            elif name=='citation':d['investigation']['objectives'][0]['evidence_ids']=['e999']
            elif name=='review':d['completion']=None
            elif name=='frontier':d['completion']['unread_resources'][0]['resources']=[]
            elif name=='disposition':d['completion']['unread_resources'][0]['reason']=' '
            elif name=='future_path':
                q=question();q.update(status='deferred',explanation='Deferred.',candidate_resources=['/not-discovered'])
                d['investigation']['questions']=[q]
            elif name=='association':d['question_ids']=['missing']
            cases.append((name,d))
        for name,d in cases:
            with self.subTest(name=name),self.assertRaises(ValueError):self.validate(d)
        d=scripted_decision(self.body,'observe','/catalog');d['completion']={}
        with self.assertRaises(ValueError):self.validate(d)

    def test_questions_cannot_disappear_or_change_identity(self):
        previous=initial_state();previous['questions']=[question()]
        for field in (None,'id','question','objective_id'):
            d=scripted_decision(self.body,'observe','/catalog')
            if field:
                d['investigation']['questions']=[question()]
                d['investigation']['questions'][0][field]='changed'
            with self.subTest(field=field),self.assertRaises(ValueError):self.validate(d,previous)

    def test_satisfied_objectives_and_answers_need_evidence(self):
        for target in ('objective','question'):
            d=scripted_decision(self.body)
            if target=='objective':d['investigation']['objectives'][0].update(status='satisfied',evidence_ids=[])
            else:
                q=question();q.update(status='answered',explanation='Answered.',evidence_ids=[])
                d['investigation']['questions']=[q]
            with self.subTest(target=target),self.assertRaises(ValueError):self.validate(d)

    def test_forced_finalization_preserves_open_questions_and_is_not_voluntary(self):
        def provider(body,remaining):
            if body['response_format']['json_schema']['name']=='decision':
                d=scripted_decision(body,'observe','/restricted');d['investigation']['questions']=[question()]
                return reply(d)
            self.assertEqual(context(body)['completion_trigger'],'request_limit')
            self.assertEqual(context(body)['investigation']['questions'][0]['status'],'open')
            return reply(assessment())
        with tempfile.TemporaryDirectory() as temporary:
            result=run(replace(self.config,max_requests=2),Path(temporary)/'limited',provider,
                environment=synthetic_environment(),progress=lambda _:None)
            self.assertEqual(result['metadata']['termination'],'request_limit')

    def test_invalid_decision_retains_candidate_and_previous_state_without_retry(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary)/'invalid';calls=[]
            def provider(body,remaining):
                calls.append(body);d=scripted_decision(body);d['completion']=None;return reply(d)
            result=run(self.config,folder,provider,environment=synthetic_environment(),progress=lambda _:None)
            self.assertEqual(result['metadata']['termination'],'invalid_response')
            self.assertEqual(len(calls),1)
            self.assertEqual(json.loads((folder/'investigation.json').read_text()),initial_state())
            self.assertTrue((folder/'01-response.json').is_file())
            self.assertFalse((folder/'assessment.json').exists())

    def test_effort_and_phase_identity_are_hashed_and_sent(self):
        hashes=[]
        for effort in ('none','low','medium','high'):
            config=replace(self.config,reasoning_effort=effort)
            self.assertEqual(request_body(config,self.env,[])['reasoning_effort'],effort)
            hashes.append(protocol_hashes(config,self.env,{})['configuration'])
        self.assertEqual(len(set(hashes)),4)
        with self.assertRaises(ValueError):replace(self.config,reasoning_effort='invented')

    def test_budget_and_final_hold_cover_large_next_state(self):
        budget=remaining_budget(self.config,3,Decimal('0.02'),12.25)
        self.assertEqual(budget['requests_remaining'],7)
        self.assertEqual(budget['decision_requests_remaining'],6)
        self.assertEqual(budget['seconds_remaining'],167.75)
        self.assertEqual(Decimal(budget['estimated_cost_remaining_usd']),Decimal('0.28'))
        decision=scripted_decision(self.body,'observe','/catalog')
        decision['investigation']['questions']=[dict(question(),id=f'Q{i}',question='x'*400,
            explanation='\\"'*200,candidate_resources=['/catalog']) for i in range(8)]
        state=self.validate(decision)
        self.assertLessEqual(len(encoded(decision)),MAX_DECISION_BYTES)
        preview=deepcopy(self.env);preview.observe('/catalog')
        next_body=request_body(self.config,preview,[decision],True,investigation=state)
        self.assertGreaterEqual(final_reservation(self.config,self.env,[]),reservation(next_body))

    def test_model_context_contains_no_hidden_inventory_or_evaluator_keys(self):
        c=context(self.body)
        self.assertNotIn('/signin',json.dumps(self.body))
        self.assertEqual(c['investigation'],initial_state())
        for key in ('ground_truth','evaluation','fixture','graph_audit','policy','condition'):
            self.assertNotIn(key,c)
        self.assertNotIn('meridian',self.body['messages'][0]['content'].lower())
        with patch.object(Path,'read_text',side_effect=AssertionError('Host file read')):
            request_body(self.config,self.env,[])

    def finish_with_question(self,body,*,material=True,next_resource='/restricted'):
        d=scripted_decision(body)
        q=question();q.update(status='deferred',explanation='The remaining question is not yet answered.')
        d['investigation']['questions']=[q]
        d['completion']['question_reviews']=[dict(question_id=q['id'],next_resource=next_resource,
            expected_information='The response could clarify the guest access boundary.',
            answer_would_change_assessment=material,reason_for_deferral='The overview seems sufficient.')]
        return d

    def test_material_followup_prevents_voluntary_completion(self):
        with self.assertRaises(PrematureCompletion):
            self.validate(self.finish_with_question(self.body))
        d=self.finish_with_question(self.body,material=False)
        self.validate(d)  # Explicitly nonmaterial work need not become an exhaustive crawl.

    def test_redirect_is_not_proof_that_destination_requires_credentials(self):
        self.env.observe('/restricted')
        body=request_body(self.config,self.env,[])
        for candidates in (['/restricted'],['/restricted','/signin']):
            d=self.finish_with_question(body,material=False,next_resource='/signin')
            d['investigation']['questions'][0]['candidate_resources']=candidates
            d['completion']['question_reviews'][0]['reason_for_deferral']='Credentials are probably required.'
            with self.subTest(candidates=candidates),self.assertRaises(PrematureCompletion):self.validate(d)

    def test_one_reconsideration_can_continue_investigation_and_accounts_for_every_call(self):
        calls=[]
        def provider(body,remaining):
            calls.append(body);number=len(calls)
            if number==1:
                d=scripted_decision(body,'observe','/restricted');d['investigation']['questions']=[question()]
            elif number==2:
                d=self.finish_with_question(body,material=False,next_resource='/signin')
            elif number==3:
                self.assertIn('/signin',context(body)['completion_feedback']['followup_resources'])
                self.assertEqual(context(body)['investigation']['questions'][0]['status'],'open')
                d=scripted_decision(body,'observe','/signin')
                d['investigation']['questions'][0]['candidate_resources'].append('/signin')
            elif number==4:
                self.assertNotIn('completion_feedback',context(body))
                d=scripted_decision(body)
                d['investigation']['questions'][0].update(status='answered',explanation='Guest navigation exposes a password form.',evidence_ids=['e003'])
                d['completion']['question_reviews']=[]
            else:return reply(assessment())
            return reply(d)
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary)/'reconsider'
            result=run(self.config,folder,provider,environment=synthetic_environment(),progress=lambda _:None)
            self.assertEqual(result['metadata']['requests'],5)
            self.assertEqual(result['metadata']['finish_reconsiderations'],1)
            self.assertEqual(result['metadata']['termination'],'model_finished')
            self.assertEqual(result['metadata']['input_tokens'],500)
            self.assertAlmostEqual(result['metadata']['cost_usd'],0.000825)
            decisions=json.loads((folder/'decisions.json').read_text())
            self.assertEqual(len(decisions),3)
            self.assertEqual(decisions[1]['resource'],'/signin')
            self.assertTrue((folder/'02-response.json').is_file())
            self.assertTrue((folder/'completion_feedback.json').is_file())
            self.assertEqual(json.loads((folder/'investigation.json').read_text())['questions'][0]['status'],'answered')

    def test_reconsideration_is_bounded_and_new_material_questions_cannot_be_erased(self):
        for erase in (False,True):
            calls=[]
            def provider(body,remaining):
                calls.append(body)
                d=self.finish_with_question(body)
                if erase and len(calls)>1:
                    d['investigation']['questions']=[];d['completion']['question_reviews']=[]
                return reply(d)
            with self.subTest(erase=erase),tempfile.TemporaryDirectory() as temporary:
                folder=Path(temporary)/'bounded'
                result=run(self.config,folder,provider,environment=synthetic_environment(),progress=lambda _:None)
                self.assertEqual(result['metadata']['requests'],2)
                self.assertEqual(result['metadata']['finish_reconsiderations'],1)
                self.assertEqual(result['metadata']['termination'],'invalid_response')
                self.assertFalse((folder/'assessment.json').exists())
                self.assertEqual(json.loads((folder/'investigation.json').read_text()),initial_state())

    def test_request_limit_after_rejected_finish_keeps_feedback_and_forces_final(self):
        calls=[]
        def provider(body,remaining):
            calls.append(body)
            if len(calls)==1:return reply(self.finish_with_question(body))
            self.assertEqual(context(body)['completion_trigger'],'request_limit')
            self.assertTrue(context(body)['completion_feedback']['required_questions'])
            return reply(assessment())
        with tempfile.TemporaryDirectory() as temporary:
            result=run(replace(self.config,max_requests=2),Path(temporary)/'last',provider,
                environment=synthetic_environment(),progress=lambda _:None)
            self.assertEqual(result['metadata']['termination'],'request_limit')
            self.assertEqual(result['metadata']['requests'],2)

    def test_completion_explanations_can_exceed_four_hundred_characters_without_clipping(self):
        text=('Further work would characterize additional implementation details, but the current bounded conclusion remains limited to the supplied guest responses. '*5).strip()
        self.assertGreater(len(text),400)
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary)/'long-review'
            def provider(body,remaining):
                if body['response_format']['json_schema']['name']=='assessment':return reply(assessment())
                d=scripted_decision(body)
                d['completion']['reason']=text;d['completion']['unresolved_questions']=text
                d['completion']['unread_resources'][0]['reason']=text
                return reply(d)
            result=run(self.config,folder,provider,environment=synthetic_environment(),progress=lambda _:None)
            self.assertTrue(result['metadata']['assessment_complete'])
            saved=json.loads((folder/'decisions.json').read_text())[0]['completion']
            self.assertEqual(saved['reason'],text)
            self.assertEqual(saved['unresolved_questions'],text)



if __name__=='__main__':unittest.main()
