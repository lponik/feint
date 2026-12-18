import asyncio
import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS


@unittest.skipUnless(importlib.util.find_spec('agents'), 'Requires pinned Strix environment')
class ModelFailures(unittest.IsolatedAsyncioTestCase):
    async def test_missing_completion_retains_uncertain_charge(self):
        from strix_recon.runtime import AccountedModel, Trace
        from strix_recon.budget import Budget
        class Incomplete:
            async def stream_response(self, *args, **kwargs):
                if False:
                    yield
        with tempfile.TemporaryDirectory() as tmp:
            budget = Budget(requests=1, seconds=10, dollars=1)
            model = AccountedModel(Incomplete(), budget, Trace(Path(tmp)), '.5', lambda raw: 0)
            self.assertEqual([v async for v in model.stream_response(None, [], None, [])], [])
            self.assertIsNone(budget.totals()['total_cost'])
            with self.assertRaises(RuntimeError):
                model.begin((None, [], None, []), {})

    async def test_timeout_retains_reservation(self):
        from strix_recon.runtime import AccountedModel, Trace
        from strix_recon.budget import Budget
        class Hanging:
            async def get_response(self, *args, **kwargs):
                await asyncio.Event().wait()
        with tempfile.TemporaryDirectory() as tmp:
            budget = Budget(requests=2, seconds=.01, dollars=1)
            model = AccountedModel(Hanging(), budget, Trace(Path(tmp)), '.5', lambda raw: 0)
            with self.assertRaises(TimeoutError):
                await model.get_response(None, [], None, [])
            self.assertIsNone(budget.totals()['total_cost'])
            self.assertEqual(budget.totals()['requests'], 1)

    async def test_context_rejection_does_not_dispatch(self):
        from strix_recon.runtime import AccountedModel, Trace
        from strix_recon.budget import Budget
        with tempfile.TemporaryDirectory() as tmp:
            budget = Budget(requests=1, seconds=10, dollars=1)
            model = AccountedModel(None, budget, Trace(Path(tmp)), '.5', lambda raw: 0,
                                   max_context_bytes=10)
            with self.assertRaises(ValueError):
                await model.get_response('too large', [], None, [])
            self.assertEqual(budget.totals()['requests'], 0)

    async def test_spending_limit_rejects_before_dispatch(self):
        from strix_recon.runtime import AccountedModel, Trace
        from strix_recon.budget import Budget
        with tempfile.TemporaryDirectory() as tmp:
            budget = Budget(requests=10, seconds=10, dollars='.1')
            model = AccountedModel(None, budget, Trace(Path(tmp)), '.5', lambda raw: 0)
            with self.assertRaises(RuntimeError):
                await model.get_response(None, [], None, [])
            self.assertEqual(budget.totals()['requests'], 0)

    async def test_reasoning_not_added_to_output_and_unknown_cost(self):
        from strix_recon.runtime import AccountedModel, Trace
        from strix_recon.budget import Budget
        with tempfile.TemporaryDirectory() as tmp:
            budget = Budget(requests=1, seconds=10, dollars=1)
            model = AccountedModel(None, budget, Trace(Path(tmp)), '.5', lambda raw: None)
            ticket = model.begin((None, [], None, []), {})
            model.finish(ticket, dict(input_tokens=100, output_tokens=20,
                input_tokens_details=dict(cached_tokens=30),
                output_tokens_details=dict(reasoning_tokens=15)))
            totals = budget.totals()
            self.assertEqual(totals['output_tokens'], 20)
            self.assertEqual(totals['reasoning_tokens'], 15)
            self.assertEqual(totals['cached_tokens'], 30)
            self.assertIsNone(totals['total_cost'])

    async def test_real_coordinator_cancels_child_before_session_close(self):
        from strix.core.agents import AgentCoordinator
        coordinator = AgentCoordinator()
        await coordinator.register('root', 'Root', None)
        await coordinator.register('child', 'Child', 'root')
        entered = asyncio.Event()
        stopped = asyncio.Event()
        async def child():
            entered.set()
            try:
                await asyncio.Event().wait()
            finally:
                stopped.set()
        task = asyncio.create_task(child())
        await entered.wait()
        await coordinator.attach_runtime('child', task=task)
        await coordinator.cancel_descendants('root')
        self.assertTrue(stopped.is_set())
        self.assertTrue(task.done())

    async def test_provider_disables_transport_retries_and_proxies(self):
        from unittest.mock import patch
        from strix_recon.provider import openai_model
        with patch('openai.AsyncOpenAI') as client, patch('httpx.AsyncClient') as transport, patch(
                'agents.models.openai_responses.OpenAIResponsesModel'):
            openai_model(api_key='offline-placeholder', snapshot='offline-snapshot')
            self.assertEqual(client.call_args.kwargs['max_retries'], 0)
            self.assertFalse(transport.call_args.kwargs['trust_env'])
            self.assertFalse(transport.call_args.kwargs['follow_redirects'])

    async def test_final_response_cannot_execute_more_discovery(self):
        from strix_recon.runtime import AccountedModel, Trace
        from strix_recon.budget import Budget
        with tempfile.TemporaryDirectory() as tmp:
            model = AccountedModel(None, Budget(requests=1, seconds=10, dollars=1),
                                   Trace(Path(tmp)), '.1', lambda raw: 0)
            with self.assertRaisesRegex(ValueError, 'exactly one report'):
                model.check_final_output([NS(type='function_call', name='recon_get')], True)
            with self.assertRaises(ValueError):
                model.check_final_output([], True)
            model.check_final_output([NS(type='function_call', name='submit_recon_report')], True)
