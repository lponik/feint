"""Offline size and cost feasibility: python3 -B -m agent.preflight."""
import argparse
from copy import deepcopy
from dataclasses import asdict
from decimal import Decimal
import json

from .agent import encoded, final_context_bytes, final_reservation, request_body, reservation
from .config import Config
from .environment import Environment, REPRESENTATION, response_bytes


def sequence_estimate(paths, config):
    """Size diagnostic only. This sequence is never used to choose live actions."""
    env = Environment()
    env.observe('/')
    decisions = []
    requests = []
    for path in paths:
        body = request_body(config, env, decisions)
        requests.append(body)
        decision = dict(action='observe',resource=path)
        decisions.append(decision)
        env.observe(path)
    # Include a voluntary finish decision when the request count permits it.
    if len(requests)+1 < config.max_requests:
        requests.append(request_body(config, env, decisions))
        decisions.append(dict(action='finish',resource=None))
    requests.append(request_body(config, env, decisions,True))
    reserves = [reservation(body) for body in requests]
    final = reserves[-1]
    return dict(paths=['/',*paths],requests=len(requests),
        request_bytes=[len(encoded(body)) for body in requests],
        cumulative_input_token_upper_bound=sum(len(encoded(body))+4096 for body in requests),
        estimated_max_cost_usd=float(sum(reserves)),final_reservation_usd=float(final),
        final_reservation_feasible=sum(reserves)<=Decimal(str(config.max_cost)) and
            len(requests)<=config.max_requests and all(len(encoded(body))<=config.max_context_bytes for body in requests),
        note='UTF-8 byte upper bounds plus 4096 framing tokens per request; maximum output; no cache discounts. '
             'Uses nominal initial investigation state and minimal action history, not maximum state growth. '
             'The controller can force completion earlier than this diagnostic sequence.')


def analyze(config=None):
    config = config or Config()
    env = Environment()
    env.observe('/')
    first = request_body(config,env,[])
    complete = deepcopy(env)
    while complete.available:
        complete.observe(complete.available[0])
    sizes = [row['rendered_bytes'] for row in complete.telemetry]
    # Three diagnostic paths: brief catalog review, mixed evidence, HTML-heavy.
    # Every path is checked by Environment.observe(), never dispatched to a model.
    scenarios = {
        'landing_only': [],
        'catalog_review': ['/docs.html','/services.json'],
        'mixed_evidence': ['/docs.html','/services.json','/health.html','/incidents.json'],
        'html_heavy': ['/docs.html','/releases.html','/health.html','/edge-gateway.html',
                       '/identity.html','/invoice-worker.html','/events-api.html','/notification-relay.html'],
    }
    return dict(representation=REPRESENTATION,configuration=asdict(config),
        legacy_fixture_sha256=env.fixture_sha256,response_fixture_sha256=env.response_fixture_sha256,
        total_body_bytes=sum(len(r['body'].encode()) for r in env.responses.values()),
        total_recorded_response_bytes=sum(len(response_bytes(r)) for r in env.responses.values()),
        reachable_resources=len(sizes),fixture_entries=len(env.resources),
        landing_observation_bytes=env.telemetry[0]['rendered_bytes'],
        average_observation_bytes=sum(sizes)/len(sizes),largest_observation_bytes=max(sizes),
        estimated_observation_tokens=dict(method='UTF-8 bytes upper bound',
            average=sum(sizes)/len(sizes),largest=max(sizes)),
        initial_request_bytes=len(encoded(first)),initial_request_reservation_usd=float(reservation(first)),
        initial_final_hold_usd=float(final_reservation(config,env,[])),
        initial_decision_and_final_hold_feasible=reservation(first)+final_reservation(config,env,[])<=Decimal(str(config.max_cost)),
        largest_next_final_request_bytes=final_context_bytes(config,env,[]),
        scenarios={name:sequence_estimate(paths,config) for name,paths in scenarios.items()},
        limitations=['Costs are conservative estimates, not provider billing guarantees.',
                     'No tokenizer dependency or live inference is used. Actual usage is unknown until reported.',
                     'A longer or different discovery path can force budget/context completion.',
                     'Scenario estimates omit model-authored state growth; initial holds include its bounded allowance.',
                     'No model attention or semantic correctness is inferred from delivery.'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args(argv)
    print(json.dumps(analyze(),indent=2,allow_nan=False))


if __name__ == '__main__':
    main()
