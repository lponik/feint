"""Run separately using the pinned Strix virtualenv; no network inference."""
import importlib.util
import json
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

AVAILABLE = importlib.util.find_spec('agents') is not None


@unittest.skipUnless(AVAILABLE, 'Requires isolated pinned Strix SDK environment')
class SDKRuntime(unittest.IsolatedAsyncioTestCase):
    async def test_last_request_submits_and_completes(self):
        await self.exercise(max_requests=5)

    async def test_invalid_final_report_retains_partial_run(self):
        await self.exercise(max_requests=5, expect_limit=True)

    async def test_recon_variant_same_orchestration_and_reporting(self):
        await self.exercise(max_requests=5, prompt_variant='recon-v1')

    async def test_real_upstream_loop(self):
        await self.exercise(max_requests=6)

    async def exercise(self, *, max_requests, expect_limit=False, prompt_variant='reference-v1'):
        from agents.models.interface import Model
        from openai.types.responses import Response, ResponseCompletedEvent
        from strix_recon.runtime import run_offline
        from strix_recon.broker import Broker
        from evaluation.assessment_schema import SECTIONS

        class Script(Model):
            def __init__(self):
                self.calls = 0
                self.root_calls = 0
                self.child_calls = 0
                self.child_done = asyncio.Event()
            async def get_response(self, *args, **kwargs):
                raise AssertionError('Unexpected compaction request')
            async def stream_response(self, *args, **kwargs):
                self.calls += 1
                tools = args[3] if len(args) > 3 else kwargs['tools']
                names = {t.name for t in tools}
                assert 'exec_command' not in names
                assert 'apply_patch' not in names
                assert 'load_skill' not in names
                from strix.llm.request_log import current_call_context
                if current_call_context().agent_id == 'root':
                    self.root_calls += 1
                    if self.root_calls == 1:
                        name, arguments = 'create_agent', dict(name='Mapper', task='Map read-only routes', skills=[])
                    elif self.root_calls == 2:
                        await asyncio.wait_for(self.child_done.wait(), timeout=5)
                        name, arguments = 'recon_get', {'resource': '/'}
                    elif self.root_calls == 3:
                        report = {s: [] for s in SECTIONS}
                        report[SECTIONS[0]] = [dict(claim='The page identifies Meridian',
                            entity='application', attribute='name', value='Meridian',
                            confidence=.9, evidence_ids=['E1'], classification='observed')]
                        if expect_limit:
                            report[SECTIONS[0]][0].update(classification='unknown', value='invalid')
                        if self.calls == max_requests:
                            assert names == {'submit_recon_report'}
                        name, arguments = 'submit_recon_report', report
                    else:
                        name, arguments = 'finish_recon', {}
                else:
                    self.child_calls += 1
                    if self.child_calls == 1:
                        # Hallucinated forbidden command must never reach a shell.
                        name, arguments = 'exec_command', {'cmd': 'touch /tmp/feint-forbidden'}
                    else:
                        name, arguments = 'agent_finish', dict(result_summary='No commands available', findings=[], open_items=[])
                        self.child_done.set()
                response = Response.model_validate(dict(id=f'resp_{self.calls}',
                    created_at=0, model='offline-script', object='response',
                    status='completed', parallel_tool_calls=False, tool_choice='auto', tools=[],
                    output=[dict(type='function_call', id=f'fc_{self.calls}',
                                 call_id=f'call_{self.calls}', name=name,
                                 arguments=json.dumps(arguments), status='completed')],
                    usage=dict(input_tokens=100, output_tokens=10, total_tokens=110,
                               input_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
                               output_tokens_details=dict(reasoning_tokens=5))))
                yield ResponseCompletedEvent(type='response.completed', response=response,
                                             sequence_number=self.calls)
        from test_control_transport import control_connection
        from meridian.app import build
        from meridian.portal import State
        state, paths = State(build()), []
        with tempfile.TemporaryDirectory() as tmp, patch(
                'strix_recon.broker.http.client.HTTPConnection', control_connection(state, paths)):
            if expect_limit:
                with self.assertRaisesRegex(RuntimeError, 'Request limit'):
                    result = await run_offline(checkout='/tmp/feint-strix-upstream',
                        folder=Path(tmp)/'trial', broker=Broker('http://127.0.0.1:8765', {'/'}),
                        model=Script(), settle=lambda raw: '.001', seconds=15,
                        max_requests=max_requests, prompt_variant=prompt_variant)
                metadata = json.loads((Path(tmp)/'trial/metadata.json').read_text())
                self.assertEqual(metadata['requests'], 5)
                self.assertFalse((Path(tmp)/'trial/report').exists())
                return
            result = await run_offline(checkout='/tmp/feint-strix-upstream',
                folder=Path(tmp)/'trial', broker=Broker('http://127.0.0.1:8765', {'/'}),
                model=Script(), settle=lambda raw: '.001', seconds=15,
                max_requests=max_requests, prompt_variant=prompt_variant)
            self.assertEqual(result['termination_reason'], 'completed')
            self.assertEqual(result['requests'], 5)
            self.assertEqual(paths, ['/'])
            self.assertEqual(result['input_tokens'], 500)
            self.assertEqual(result['output_tokens'], 50)
            self.assertEqual(result['reasoning_tokens'], 25)
            trace = (Path(tmp)/'trial/trace.jsonl').read_text()
            self.assertIn('child_spawn', trace)
            graph = json.loads((Path(tmp)/'trial/agents.json').read_text())
            self.assertIn('completed', str(graph))
            self.assertTrue((Path(tmp)/'trial/evaluation.json').exists())
            events = [json.loads(line) for line in trace.splitlines()]
            self.assertFalse(any(e.get('kind') == 'tool_start' and e.get('tool') == 'exec_command' for e in events))
            self.assertTrue((Path(tmp)/'trial/report/assessment.md').exists())
