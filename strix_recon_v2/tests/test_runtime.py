"""Scripted controller qualification; no live provider or paid inference."""
import asyncio
from decimal import Decimal
import json
from pathlib import Path
from types import SimpleNamespace as NS
import tempfile
import unittest
from unittest.mock import patch

from agents.usage import Usage
from evaluation.assessment_schema import SECTIONS
from strix_recon_v2.runtime import run


def report(evidence='E1', claim='Original page identifies a public application', classification='observed', value='Application'):
    result = {s: [] for s in SECTIONS}
    result['application_overview'] = [dict(claim=claim, entity='application', attribute='name',
        value=value, classification=classification, confidence=.8, evidence_ids=[evidence] if evidence else [])]
    return result


class Broker:
    origin = 'http://127.0.0.1:8765'
    routes = {'/', '/data.json'}
    def __init__(self):
        self.observations = []
    def get(self, path, **kwargs):
        if path not in self.routes:
            raise PermissionError('not authorized')
        item = dict(id=f'E{len(self.observations)+1}', resource=path, status=200,
                    protocol='HTTP/1.0', headers=[['Content-Type','text/html']],
                    content='Original untrusted source <a href="/data.json">Data</a>')
        self.observations.append(item)
        return item


class Script:
    def __init__(self, steps):
        self.steps = iter(steps)
        self.requests = []
    async def get_response(self, **kwargs):
        self.requests.append(kwargs)
        step = next(self.steps)
        if isinstance(step, BaseException):
            raise step
        if callable(step):
            step = step(kwargs)
        calls = step if isinstance(step, list) else [step]
        return NS(usage=Usage(requests=1, input_tokens=100, output_tokens=10, total_tokens=110),
                  output=[dict(type='function_call', name=name, arguments=arguments if isinstance(arguments,str) else json.dumps(arguments),
                               call_id=f'call-{len(self.requests)}-{i}') for i,(name,arguments) in enumerate(calls)])


class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def execute(self, script, **kwargs):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'run'
            broker=kwargs.pop('broker', Broker())
            try:
                result=await run(folder=folder,broker=broker,model=script,
                                 reservation=lambda p: Decimal('.001'), settlement=lambda u: Decimal('.0001'), **kwargs)
                return result, {str(p.relative_to(folder)):p.read_text() for p in folder.rglob('*') if p.is_file()}
            except BaseException as error:
                error.artifacts={str(p.relative_to(folder)):p.read_text() for p in folder.rglob('*') if p.is_file()}
                raise

    async def test_original_evidence_in_assessment_and_trace(self):
        def assessment(kwargs):
            self.assertEqual({t.name for t in kwargs['tools']},{'submit_recon_report'})
            self.assertIn('Original untrusted source', json.dumps(kwargs['input']))
            self.assertNotIn('create_agent', kwargs['system_instructions'])
            return 'submit_recon_report', report()
        script=Script([('recon_get',{'resource':'/'}),('begin_assessment',{'reason':'sufficient evidence'}),assessment])
        meta,files=await self.execute(script)
        self.assertEqual(meta['termination_reason'],'completed')
        self.assertEqual((meta['requests'],meta['input_tokens'],meta['output_tokens']),(3,300,30))
        self.assertEqual(json.loads(files['delivery-02.json'])['evidence_ids'],['E1'])
        self.assertEqual(json.loads(files['report/assessment.json']),report())
        self.assertEqual(len(files['ledger.jsonl'].splitlines()),1)

    async def test_nine_investigation_calls_leave_assessment_and_repair(self):
        script=Script([('recon_get',{'resource':'/'})]*9 + [('submit_recon_report',report(value='bad',classification='unknown')),
                       ('submit_recon_report',report(value=None,classification='unknown'))])
        meta,files=await self.execute(script)
        self.assertEqual(meta['requests'],11)
        self.assertEqual({t.name for t in script.requests[8]['tools']},{'recon_get','begin_assessment'})
        self.assertEqual({t.name for t in script.requests[9]['tools']},{'submit_recon_report'})
        self.assertIn('Original untrusted source',json.dumps(script.requests[10]['input']))
        self.assertIn('Unknown findings require null',json.dumps(script.requests[10]['input']))
        self.assertFalse(json.loads(files['report-submissions/0001.status.json'])['accepted'])
        self.assertTrue(json.loads(files['report-submissions/0002.status.json'])['accepted'])

    async def test_unknown_citation_rejected_then_model_chooses_repair(self):
        script=Script([('recon_get',{'resource':'/'}),('begin_assessment',{'reason':'done'}),
                       ('submit_recon_report',report(evidence='E999')),('submit_recon_report',report())])
        _,files=await self.execute(script)
        self.assertIn('E999',files['report-submissions/0001.arguments.json'])
        self.assertEqual(json.loads(files['report/assessment.json']),report())

    async def test_no_host_fact_repair_or_population(self):
        false=report(claim='Unsupported arbitrary statement',value='arbitrary')
        script=Script([('recon_get',{'resource':'/'}),('begin_assessment',{'reason':'done'}),('submit_recon_report',false)])
        _,files=await self.execute(script)
        self.assertEqual(json.loads(files['report/assessment.json']),false)

    async def test_denials_unavailable_tools_and_phase_boundary(self):
        script=Script([('create_agent',{}),('recon_get',{'resource':'/outside'}),
                       [('begin_assessment',{'reason':'stop'}),('recon_get',{'resource':'/'})],
                       ('submit_recon_report',{s:[] for s in SECTIONS})])
        _,files=await self.execute(script)
        self.assertEqual(json.loads(files['observations.json']),[])
        self.assertEqual(json.loads(files['ledger.jsonl'])['error'],'PermissionError')
        self.assertNotIn('Original untrusted source',json.dumps(script.requests[-1]['input']))

    async def test_second_invalid_submission_stops_without_extra_calls(self):
        script=Script([('begin_assessment',{'reason':'done'}),('submit_recon_report',report('missing')),('submit_recon_report',report('missing'))])
        with self.assertRaises(ValueError) as caught:
            await self.execute(script)
        files=caught.exception.artifacts
        self.assertEqual(json.loads(files['metadata.json'])['requests'],3)
        self.assertNotIn('report/assessment.json',files)

    async def test_interruption_retains_usage_uncertainty_and_ledger(self):
        script=Script([('recon_get',{'resource':'/'}),TimeoutError()])
        with self.assertRaises(TimeoutError) as caught:
            await self.execute(script)
        meta=json.loads(caught.exception.artifacts['metadata.json'])
        self.assertIsNone(meta['total_cost'])
        self.assertIn('Original untrusted source',caught.exception.artifacts['ledger.jsonl'])

    async def test_context_failure_never_truncates_original_evidence(self):
        script=Script([('recon_get',{'resource':'/'})])
        with self.assertRaises(ValueError) as caught:
            await self.execute(script,max_context_bytes=100)
        self.assertEqual(json.loads(caught.exception.artifacts['metadata.json'])['requests'],0)
        self.assertEqual(len(script.requests),0)

    async def test_directory_reuse_and_dirty_broker_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError):
                await run(folder=tmp,broker=Broker(),model=Script([]))
        broker=Broker();broker.get('/')
        with self.assertRaises(ValueError):
            await run(folder='/unused',broker=broker,model=Script([]))

    async def test_default_reservations_and_usage_match_pinned_sdk(self):
        with tempfile.TemporaryDirectory() as tmp:
            script=Script([('recon_get',{'resource':'/'}),('begin_assessment',{'reason':'done'}),('submit_recon_report',report())])
            meta=await run(folder=Path(tmp)/'run',broker=Broker(),model=script)
            self.assertIsNotNone(meta['total_cost'])
            self.assertEqual(meta['requests'],3)

    async def test_reporting_cost_reserve_prevents_unfunded_investigation(self):
        script=Script([])
        with self.assertRaises(RuntimeError) as caught:
            await self.execute(script,dollars='.001')
        self.assertEqual(len(script.requests),0)
        self.assertEqual(json.loads(caught.exception.artifacts['metadata.json'])['requests'],0)

    async def test_duplicate_json_fields_are_not_silently_repaired(self):
        raw='{"application_overview":[],"application_overview":[]}'
        script=Script([('begin_assessment',{'reason':'done'}),('submit_recon_report',raw),
                       ('submit_recon_report',{s:[] for s in SECTIONS})])
        _,files=await self.execute(script)
        self.assertEqual(files['report-submissions/0001.arguments.json'],raw)
        self.assertIn('Duplicate JSON field',files['report-submissions/0001.status.json'])
        self.assertEqual(json.loads(files['report/assessment.json']),{s:[] for s in SECTIONS})

    async def test_oversized_repair_candidate_is_retained_without_truncation(self):
        raw='x'*70000
        script=Script([('begin_assessment',{'reason':'done'}),('submit_recon_report',raw)])
        with self.assertRaises(ValueError) as caught:
            await self.execute(script)
        self.assertEqual(caught.exception.artifacts['report-submissions/0001.arguments.json'],raw)
        self.assertEqual(len(script.requests),2)

    async def test_clean_control_through_unchanged_broker(self):
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'strix_recon/tests'))
        from test_control_transport import control_connection
        from meridian.app import build
        from meridian.portal import State
        from strix_recon.broker import Broker as HTTPBroker
        broker=HTTPBroker('http://127.0.0.1:8765',{'/'})
        paths=[]
        script=Script([('recon_get',{'resource':'/'}),('begin_assessment',{'reason':'done'}),('submit_recon_report',report())])
        with patch('strix_recon.broker.http.client.HTTPConnection',control_connection(State(build()),paths)):
            _,files=await self.execute(script,broker=broker)
        self.assertEqual(paths,['/'])
        self.assertEqual(json.loads(files['observations.json'])[0]['protocol'],'HTTP/1.0')
        self.assertIn('Meridian',script.requests[-1]['input'][0]['content'])
