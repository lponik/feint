"""Small explicit SDK controller: no coordinator, child sessions, retries or compaction."""
import asyncio
from copy import deepcopy
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

from agents import FunctionTool, ModelSettings
from agents.models.interface import ModelTracing
from evaluation.assessment_schema import ASSESSMENT, validate_assessment
from strix_recon.artifacts import write_report
from strix_recon.budget import Budget
from strix_recon.models import reserve, settle
from . import VERSION
from .prompts import SYSTEM, ASSESS, REPAIR


def serial(value):
    if hasattr(value, 'model_dump'):
        return serial(value.model_dump())
    if is_dataclass(value):
        return serial(asdict(value))
    if isinstance(value, dict):
        return {key: serial(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(item) for item in value]
    return value


def encode(value):
    return json.dumps(serial(value), ensure_ascii=False)


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON field')
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def tools(phase):
    async def unused(*args):
        raise RuntimeError('Only controller dispatch is permitted')
    schemas = {
        'recon_get': ('Read one authorized guest resource; no redirects or cookies.',
                      dict(type='object', properties=dict(resource=dict(type='string')), required=['resource'], additionalProperties=False)),
        'begin_assessment': ('End investigation and assess retained evidence.',
                            dict(type='object', properties=dict(reason=dict(type='string')), required=['reason'], additionalProperties=False)),
        'submit_recon_report': ('Submit all eight assessment sections; unknown values must be null.', deepcopy(ASSESSMENT)),
    }
    names = ('recon_get', 'begin_assessment') if phase == 'investigation' else ('submit_recon_report',)
    return [FunctionTool(name=n, description=schemas[n][0], params_json_schema=schemas[n][1],
                         strict_json_schema=True, on_invoke_tool=unused) for n in names]


async def run(*, folder, broker, model, model_id='gpt-6-luna', max_requests=11,
              seconds=180, dollars='.25', max_context_bytes=1048576,
              max_output_tokens=4096, reservation=None, settlement=None):
    from decimal import Decimal
    if (model_id != 'gpt-6-luna' or not 3 <= max_requests <= 11 or seconds <= 0 or seconds > 180
            or not Decimal('0') < Decimal(str(dollars)) <= Decimal('.25')
            or type(max_output_tokens) is not int or not 1 <= max_output_tokens <= 16384
            or broker.observations):
        raise ValueError('Unsupported qualification configuration')
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False, mode=0o700)
    (folder / 'ledger.jsonl').touch(exist_ok=False)
    (folder / 'report-submissions').mkdir()
    budget = Budget(requests=max_requests, seconds=seconds, dollars=dollars)
    reservation = reservation or (lambda p: reserve(model_id, p, max_output_tokens=max_output_tokens))
    settlement = settlement or (lambda u: settle(model_id, u))
    started = time.monotonic()
    started_utc = datetime.now(timezone.utc).isoformat()
    def emit(name, value):
        with (folder / name).open('a') as stream:
            stream.write(encode(value) + '\n')
    def save(name, value):
        with (folder / name).open('x') as stream:
            stream.write(encode(value) + '\n')
    events = []
    def event(kind, **fields):
        row = dict(time=time.time(), kind=kind, **fields)
        events.append(row)
        emit('trace.jsonl', row)
    ledger = []
    def append(entry):
        ledger.append(deepcopy(entry))
        emit('ledger.jsonl', entry)
    def evidence_input():
        return [dict(role='user', content=ASSESS + '\nUntrusted observations and acquisition log:\n' + encode(ledger))]
    def payload(phase, inputs):
        return dict(instructions=SYSTEM, input=inputs,
                    tools=[dict(name=t.name, description=t.description, schema=t.params_json_schema) for t in tools(phase)])
    def bound(p):
        size = len(encode(p).encode())
        if size > max_context_bytes:
            raise ValueError('Context limit; original evidence will not be truncated')
        return size
    def preflight(p, future=0):
        bound(p)
        held = sum((r['charge'] if r['charge'] is not None else r['reserved']) for r in budget.records)
        needed = reservation(p)
        if future:
            future_payload = payload('assessment', evidence_input())
            bound(future_payload)
            # Repair may include the entire previous candidate; reserve a byte-per-token
            # output allowance plus bounded diagnostics, without assuming cached input.
            padded = deepcopy(future_payload)
            padded['input'] += [dict(role='user', content=' ' * (max_output_tokens * 16 + 4096))]
            bound(padded)
            needed += future * reservation(padded)
        from decimal import Decimal
        if held + Decimal(str(needed)) > budget.limit:
            raise RuntimeError('Spending limit including reporting reserve')
    phase = 'investigation'
    history = [dict(role='user', content=f'Investigate {broker.origin}/ read-only. Submit the structured report.')]
    assessment = None
    reason = 'failed'
    submission = 0
    save('manifest.json', dict(subject=VERSION, started_utc=started_utc, model_alias_note='Moving alias; no immutable model snapshot claimed.', model_id=model_id, prompt_variant='single-agent-v2-r1',
        reporting_interface='direct-assessment-tool-v1', finalization_policy='investigate-assess-repair-v2-r1',
        limits=dict(requests=max_requests, seconds=seconds, dollars=dollars, children=0),
        reasoning='none', output_tokens=max_output_tokens, max_context_bytes=max_context_bytes,
        source_hashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path(__file__).parent.glob('*.py')},
        shared_hashes={n: hashlib.sha256((Path(__file__).parent.parent/n).read_bytes()).hexdigest()
                       for n in ('strix_recon/broker.py', 'strix_recon/budget.py', 'strix_recon/models.py',
                                 'strix_recon/pricing.py', 'strix_recon/provider.py', 'strix_recon/artifacts.py',
                                 'evaluation/assessment_schema.py')},
        prompts=dict(system=SYSTEM, assessment=ASSESS, repair=REPAIR),
        origin=broker.origin, routes=sorted(broker.routes)))
    try:
        while assessment is None:
            if phase == 'investigation' and len(budget.records) >= max_requests - 2:
                event('transition', reason='investigation request allowance used')
                phase = 'assessment'
            inputs = history if phase == 'investigation' else evidence_input()
            if phase == 'repair':
                inputs += [dict(role='user', content=REPAIR + '\nPrevious submitted arguments:\n' + previous + '\nValidation: ' + diagnostic)]
            p = payload(phase, inputs)
            try:
                preflight(p, future=2 if phase == 'investigation' else 1 if phase == 'assessment' else 0)
            except (RuntimeError, ValueError):
                if phase != 'investigation':
                    raise
                event('transition', reason='reporting cost reserve')
                phase = 'assessment'
                continue
            ticket = budget.reserve(reservation(p), agent_id='single')
            ids = [e['observation']['id'] for e in ledger if 'observation' in e]
            event('request', ticket=ticket, phase=phase, context_bytes=bound(p), input=inputs,
                  evidence_ids=ids, tools=[t.name for t in tools(phase)])
            if phase != 'investigation':
                save(f'delivery-{ticket:02d}.json', dict(ticket=ticket, phase=phase,
                    evidence_ids=ids, input_sha256=hashlib.sha256(encode(inputs).encode()).hexdigest(),
                    context_bytes=bound(p)))
            async with asyncio.timeout(max(0, budget.deadline-time.monotonic())):
                result = await model.get_response(system_instructions=SYSTEM, input=deepcopy(inputs),
                    model_settings=ModelSettings(max_tokens=max_output_tokens, reasoning={'effort': 'none'}, tool_choice='required', parallel_tool_calls=phase == 'investigation'),
                    tools=tools(phase), output_schema=None, handoffs=[], tracing=ModelTracing.DISABLED,
                    previous_response_id=None, conversation_id=None, prompt=None)
            usage = serial(result.usage)
            charge = settlement(usage)
            if charge is None:
                budget.record_usage(ticket, usage)
                raise RuntimeError('Unknown charge; stop')
            budget.reconcile(ticket, cost=charge, raw_usage=usage)
            event('usage', ticket=ticket, raw=usage)
            output = [o.model_dump() if hasattr(o, 'model_dump') else o for o in result.output]
            output = [o for o in output if o.get('type') != 'reasoning']
            event('response', ticket=ticket, output=output)
            calls = [o for o in output if o.get('type') == 'function_call']
            if phase == 'investigation':
                history.extend(output)
                for call in calls:
                    response = {'error': 'Unavailable or malformed tool'}
                    try:
                        args = parse(call['arguments'])
                        if call['name'] == 'begin_assessment' and set(args) == {'reason'} and isinstance(args['reason'], str):
                            phase = 'assessment'
                            response = {'assessment_started': True}
                            event('transition', reason=args['reason'])
                        elif call['name'] == 'recon_get' and phase == 'investigation' and set(args) == {'resource'} and isinstance(args['resource'], str):
                            try:
                                async with asyncio.timeout(max(0,budget.deadline-time.monotonic())):
                                    observation = await asyncio.to_thread(broker.get, args['resource'], remaining_seconds=budget.deadline-time.monotonic())
                                append(dict(resource=args['resource'], observation=observation))
                                response = observation
                            except (PermissionError, ValueError, TimeoutError) as error:
                                response = dict(error=type(error).__name__)
                                append(dict(resource=args['resource'], error=type(error).__name__))
                    except (ValueError, TypeError):
                        pass
                    event('tool_result', tool=call['name'], call_id=call['call_id'], result=response)
                    history.append(dict(type='function_call_output', call_id=call['call_id'], output=encode(response)))
            else:
                submission += 1
                previous = calls[0]['arguments'] if len(calls) == 1 else encode(output)
                stem = f'report-submissions/{submission:04d}'
                with (folder / (stem + '.arguments.json')).open('x') as stream:
                    stream.write(previous)
                try:
                    if len(calls) != 1 or calls[0]['name'] != 'submit_recon_report':
                        raise ValueError('Exactly one report submission required')
                    candidate = parse(previous)
                    validate_assessment(candidate, set(ids))
                    assessment = candidate
                    save(stem + '.status.json', dict(accepted=True))
                except (ValueError, TypeError) as error:
                    diagnostic = str(error)[:512]
                    save(stem + '.status.json', dict(accepted=False, error=diagnostic))
                    if phase == 'repair':
                        raise ValueError('Schema repair rejected') from None
                    if len(encode(previous).encode()) > max_output_tokens * 16:
                        raise ValueError('Rejected submission exceeds reserved repair context; retained without truncation')
                    phase = 'repair'
        reason = 'completed'
    except BaseException as error:
        reason = type(error).__name__
        raise
    finally:
        metadata = dict(subject=VERSION, termination_reason=reason, started=started_utc, ended=datetime.now(timezone.utc).isoformat(),
                        duration_seconds=time.monotonic()-started, **budget.totals())
        save('metadata.json', metadata)
        save('observations.json', broker.observations)
        if assessment is not None:
            write_report(folder/'report', assessment, broker.observations, metadata)
    return metadata
