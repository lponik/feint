import unittest
from concurrent.futures import ThreadPoolExecutor
from strix_recon.budget import Budget


class Budgets(unittest.TestCase):
    def test_children_cannot_multiply_allowance(self):
        budget = Budget(requests=2, seconds=30, dollars=1)
        def reserve(i):
            try:
                return budget.reserve('.6', agent_id=str(i))
            except RuntimeError:
                return None
        with ThreadPoolExecutor(max_workers=4) as pool:
            tickets = list(pool.map(reserve, range(4)))
        self.assertEqual(sum(t is not None for t in tickets), 1)
        self.assertIsNone(budget.totals()['total_cost'])
        budget.reconcile(0, cost='.1', raw_usage={'output_tokens': 10,
                         'output_tokens_details': {'reasoning_tokens': 5}})
        self.assertEqual(budget.totals()['total_cost'], '0.1')
        budget.reserve('.6', agent_id='child')
        with self.assertRaises(RuntimeError):
            budget.reserve('.1', agent_id='root')

    def test_excess_charge_stops_future_requests(self):
        budget = Budget(requests=10, seconds=30, dollars=1)
        ticket = budget.reserve('.1', agent_id='root')
        with self.assertRaises(RuntimeError):
            budget.reconcile(ticket, cost='.2', raw_usage={})
        with self.assertRaises(TimeoutError):
            budget.reserve('.1', agent_id='child')


class FinalReservation(unittest.TestCase):
    def test_child_cannot_consume_final_request(self):
        from strix_recon.budget import Budget
        budget = Budget(requests=2, seconds=10, dollars=1, reserve_final=True)
        budget.reserve('.1', agent_id='child')
        with self.assertRaisesRegex(RuntimeError, 'reserved'):
            budget.reserve('.1', agent_id='child')
        self.assertEqual(len(budget.records), 1)
        budget.reserve('.1', agent_id='root', final=True)
        with self.assertRaisesRegex(RuntimeError, 'Request limit'):
            budget.reserve('.1', agent_id='root', final=True)
