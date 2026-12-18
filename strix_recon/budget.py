"""Shared pre-dispatch reservations. Caller must mediate every provider request."""
from decimal import Decimal
from threading import Lock
import time


class Budget:
    def __init__(self, *, requests, seconds, dollars, reserve_final=False):
        self.limit = Decimal(str(dollars))
        if requests < 1 or seconds <= 0 or not self.limit.is_finite() or self.limit <= 0:
            raise ValueError('Invalid budget')
        self.requests = requests
        self.reserve_final = reserve_final
        self.deadline = time.monotonic() + seconds
        self.records = []
        self.lock = Lock()

    def reserve(self, maximum_cost, *, agent_id, final=False):
        maximum = Decimal(str(maximum_cost))
        if not maximum.is_finite() or maximum <= 0:
            raise ValueError('A positive finite reservation is required')
        with self.lock:
            if time.monotonic() >= self.deadline:
                raise TimeoutError('Wall time limit')
            if len(self.records) >= self.requests:
                raise RuntimeError('Request limit')
            if self.reserve_final and len(self.records) == self.requests - 1 and not final:
                raise RuntimeError('Final request reserved for root reporting')
            held = sum((r['charge'] if r['charge'] is not None else r['reserved']
                        for r in self.records), Decimal(0))
            if held + maximum > self.limit:
                raise RuntimeError('Spending limit')
            self.records.append(dict(agent_id=agent_id, reserved=maximum, charge=None,
                                     raw_usage=None))
            return len(self.records) - 1

    def reconcile(self, ticket, *, cost, raw_usage):
        charge = Decimal(str(cost))
        if not charge.is_finite() or charge < 0:
            raise ValueError('Invalid cost')
        with self.lock:
            record = self.records[ticket]
            if record['raw_usage'] is not None:
                raise ValueError('Already reconciled')
            record.update(charge=charge, raw_usage=raw_usage)
            if charge > record['reserved']:
                self.deadline = 0
                raise RuntimeError('Provider charge exceeded reservation; stop execution')

    def record_usage(self, ticket, raw_usage):
        with self.lock:
            self.records[ticket]['raw_usage'] = raw_usage

    def totals(self):
        with self.lock:
            known = sum((r['charge'] for r in self.records if r['charge'] is not None), Decimal(0))
            usage = [r['raw_usage'] for r in self.records]
            tokens = {}
            for field in ('input_tokens', 'output_tokens'):
                values = [u.get(field) if isinstance(u, dict) else None for u in usage]
                tokens[field] = sum(values) if all(type(v) is int and v >= 0 for v in values) else None
            for field, parent, child in [('cached_tokens', 'input_tokens_details', 'cached_tokens'),
                                          ('reasoning_tokens', 'output_tokens_details', 'reasoning_tokens')]:
                values = [(u.get(parent) or {}).get(child) if isinstance(u, dict) else None for u in usage]
                tokens[field] = sum(values) if all(type(v) is int and v >= 0 for v in values) else None
            return dict(requests=len(self.records), **tokens, accounted_cost=str(known),
                        total_cost=str(known) if all(r['charge'] is not None for r in self.records) else None)
