"""Run with python3 -m agent.agent --dry-run or --live."""
import argparse
from copy import deepcopy
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from getpass import getpass
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from uuid import uuid4

from .config import Config, PRICING, cost
from .environment import Environment, REPRESENTATION
from .prompts import SYSTEM, OBJECTIVE, INVESTIGATION_OBJECTIVES
from .schemas import ASSESSMENT, decision_schema, validate_assessment, evidence_diagnostics

from .investigation import (VERSION, MAX_DECISION_BYTES, initial_state,
                            validate_decision, action_history, PrematureCompletion, required_state,
                            MAX_FINISH_RECONSIDERATIONS)

ROOT = Path(__file__).resolve().parents[1]


def now():
    return datetime.now(timezone.utc).isoformat()


def encoded(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True).encode()


def save(folder, name, value):
    path = folder / name
    temporary = path.with_suffix(path.suffix+'.tmp')
    fd = os.open(temporary,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'wb') as f:
        f.write(encoded(value)+b'\n')
        f.flush()
        os.fsync(f.fileno())
    temporary.replace(path)


def provenance():
    def git(*args):
        result = subprocess.run(['git',*args],cwd=ROOT,capture_output=True,text=True,timeout=5)
        return result.stdout.strip() if result.returncode == 0 else None
    return dict(repository_commit=git('rev-parse','HEAD'),
                working_tree_dirty=bool(git('status','--porcelain')),
                control_tag_commit=git('rev-list','-n','1','feint-control-a-v1'),
                source_sha256={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest()
                               for p in sorted((ROOT/'agent').rglob('*'))
                               if p.is_file() and p.suffix in ('.py','.json','.md')})


def remaining_budget(config, attempts=0, spent=Decimal('0'), elapsed=0):
    return dict(requests_remaining=max(0,config.max_requests-attempts),
        decision_requests_remaining=max(0,config.max_requests-attempts-1),
        final_assessment_requests_reserved=1,
        estimated_cost_remaining_usd=str(max(Decimal('0'),Decimal(str(config.max_cost))-spent)),
        seconds_remaining=round(max(0,config.max_seconds-elapsed),3),
        context_byte_limit=config.max_context_bytes,
        note='Requests include final assessment; conservative reservations may force earlier finalization.')


def request_body(config, env, decisions, final=False, *, investigation=None, budgets=None,
                 completion_trigger=None, completion_feedback=None):
    schema = ASSESSMENT if final else decision_schema(env.available)
    state = investigation if investigation is not None else next(
        (item['investigation'] for item in reversed(decisions) if 'investigation' in item),initial_state())
    context = dict(objective=OBJECTIVE,investigation_objectives=INVESTIGATION_OBJECTIVES,
                   investigation=state,remaining_budget=budgets or remaining_budget(config),
                   observations=env.observations,available_resources=env.available,
                   previous_decisions=action_history(decisions),
                   instruction='Return your final assessment.' if final else 'Update the investigation and select a resource or finish.')
    if completion_feedback:context['completion_feedback']=completion_feedback
    if final:context['completion_trigger']=completion_trigger or 'preview_only'
    return dict(model=config.model,reasoning_effort=config.reasoning_effort,store=False,service_tier='default',
                max_completion_tokens=config.assessment_tokens if final else config.decision_tokens,
                response_format={'type':'json_schema','json_schema':{
                    'name':'assessment' if final else 'decision','strict':True,'schema':schema}},
                messages=[{'role':'system','content':SYSTEM},
                          {'role':'user','content':json.dumps(context,ensure_ascii=False)}])


def reservation(body):
    # UTF-8 bytes upper-bound text token counts; reserve generous framing/schema
    # overhead too. Ignore cache discounts. This is an estimate, not billing control.
    return cost(len(encoded(body))+4096,body['max_completion_tokens'])


def final_reservation(config, env, decisions, **context):
    """Worst-case final cost after any currently permitted next decision."""
    finish = decisions+[dict(action='finish',resource=None)]
    amounts = [reservation(request_body(config,env,finish,True,**context))]
    for resource in env.available:
        preview = deepcopy(env)
        preview.observe(resource)
        selected = decisions+[dict(action='observe',resource=resource)]
        amounts.append(reservation(request_body(config,preview,selected,True,**context)))
    # A next decision can replace state and add an action-history entry. Bound
    # the additional JSON escaping and budget metadata without knowing its text.
    return max(amounts)+cost(2*MAX_DECISION_BYTES+512,0)


def final_context_bytes(config, env, decisions, **context):
    """Largest final request after a currently available decision."""
    sizes = [len(encoded(request_body(config, env, decisions+[dict(action='finish',resource=None)], True,**context)))]
    for resource in env.available:
        preview = deepcopy(env)
        preview.observe(resource)
        sizes.append(len(encoded(request_body(config, preview,
            decisions+[dict(action='observe',resource=resource)], True,**context))))
    return max(sizes)+2*MAX_DECISION_BYTES+512


def protocol_hashes(config, env, source):
    def digest(value):
        return sha256(encoded(value)).hexdigest()
    initial = deepcopy(env)
    initial.discovered = {'/'}
    initial.observations = []
    initial.events = []
    initial.telemetry = []
    initial.observe('/')
    return dict(prompts=digest(dict(system=SYSTEM,objective=OBJECTIVE,investigation_objectives=INVESTIGATION_OBJECTIVES,protocol=VERSION)),
                fixture=digest(dict(legacy=env.fixture_sha256,response=env.response_fixture_sha256)),
                agent_source=digest(source),
                configuration=digest(dict(config=asdict(config),reasoning_effort=config.reasoning_effort,store=False,service_tier='default')),
                assessment_schema=digest(ASSESSMENT),decision_schema=digest(decision_schema([])),
                initial_observation=digest(initial.observations[0]))


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class ProviderFailure(Exception):
    def __init__(self, status=None, code=None):
        self.status = status
        self.code = code


def live_provider(key):
    opener = build_opener(ProxyHandler({}),NoRedirect())
    def call(body, remaining):
        request = Request('https://api.openai.com/v1/chat/completions',data=encoded(body),
                          headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
        try:
            with opener.open(request,timeout=min(remaining,60)) as response:
                raw = response.read(2_000_001)
            if len(raw)>2_000_000 or key.encode() in raw:
                raise ProviderFailure()
            result = json.loads(raw)
            if key in json.dumps(result,ensure_ascii=False):
                raise ProviderFailure()
            return result
        except HTTPError as exc:
            # Retain only a validated error code; never error bodies/messages.
            code = None
            try:
                candidate = json.loads(exc.read(65536))['error']['code']
                if isinstance(candidate,str) and re.fullmatch(r'[a-z_0-9]{1,80}',candidate) and key not in candidate:
                    code = candidate
            except (ValueError,KeyError,TypeError,OSError):
                pass
            raise ProviderFailure(exc.code,code) from None
    return call


@contextmanager
def deadline(seconds):
    enabled = threading.current_thread() is threading.main_thread()
    if enabled:
        previous = signal.getsignal(signal.SIGALRM)
        def expired(signum, frame):
            raise TimeoutError()
        signal.signal(signal.SIGALRM,expired)
        signal.setitimer(signal.ITIMER_REAL,seconds)
    try:
        yield
    finally:
        if enabled:
            signal.setitimer(signal.ITIMER_REAL,0)
            signal.signal(signal.SIGALRM,previous)


def parse_usage(reply, limit):
    u = reply['usage']
    if type(u) is not dict or type(u.get('prompt_tokens_details') or {}) is not dict:
        raise ValueError('Invalid usage')
    inp,out = u['prompt_tokens'],u['completion_tokens']
    cached = (u.get('prompt_tokens_details') or {}).get('cached_tokens',0)
    if any(type(v) is not int or v<0 for v in (inp,out,cached)) or cached>inp or out>limit:
        raise ValueError('Invalid usage')
    return inp,out,cached


def run(config, folder, provider, *, environment=None, clock=time.monotonic, progress=print):
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=False,mode=0o700)
    start = clock()
    started = now()
    env = environment or Environment()
    decisions = []
    investigation = initial_state()
    completion_feedback = None
    finish_reconsiderations = 0
    assessment = None
    attempts = 0
    total_input = total_output = total_cached = 0
    resolved_models = []
    spent = Decimal('0')
    unresolved = Decimal('0')
    termination = 'error'
    failure = None
    manifest = dict(run_id=folder.name,agent_protocol=VERSION,investigation_objectives=INVESTIGATION_OBJECTIVES,config=asdict(config),pricing=PRICING,system_instructions=SYSTEM,
                    objective=OBJECTIVE,fixture_sha256=env.fixture_sha256,**provenance())
    manifest.update(observation_representation=REPRESENTATION,application_condition=env.condition,
                    fixture_revision=env.response_fixture_revision,
                    response_fixture_sha256=env.response_fixture_sha256)
    manifest['protocol_hashes'] = protocol_hashes(config,env,manifest['source_sha256'])
    save(folder,'manifest.json',manifest)
    save(folder,'investigation.json',investigation)
    def event(kind, **fields):
        fd = os.open(folder/'events.jsonl',os.O_WRONLY|os.O_APPEND|os.O_CREAT,0o600)
        with os.fdopen(fd,'ab') as stream:
            stream.write(encoded(dict(timestamp=now(),elapsed_seconds=clock()-start,kind=kind,**fields))+b'\n')
            stream.flush()
            os.fsync(stream.fileno())
    try:
        with deadline(config.max_seconds):
            first = env.observe('/')
            event('observation',evidence_id=first['id'],resource='/')
            progress(f'Observed {first["id"]}: /')
            save(folder,'observations.json',env.observations)
            finishing = False
            finish_trigger = 'model_finished'
            while attempts < config.max_requests:
                if clock()-start >= config.max_seconds:
                    termination = 'time_limit'
                    break
                if not env.available or attempts == config.max_requests-1:
                    finishing = True
                    finish_trigger = 'resources_exhausted' if not env.available else 'request_limit'
                context = dict(investigation=investigation,completion_feedback=completion_feedback,
                    budgets=remaining_budget(config,attempts,spent,clock()-start))
                body = request_body(config,env,decisions,finishing,
                    completion_trigger=finish_trigger if finishing else None,**context)
                final_hold = Decimal('0')
                if not finishing:
                    final_hold = final_reservation(config,env,decisions,**context)
                    context_exceeded = final_context_bytes(config,env,decisions,**context) > config.max_context_bytes
                    if context_exceeded or spent+reservation(body)+final_hold > Decimal(str(config.max_cost)):
                        finishing = True
                        finish_trigger = 'context_finalized' if context_exceeded else 'budget_finalized'
                        body = request_body(config,env,decisions,True,completion_trigger=finish_trigger,**context)
                        final_hold = Decimal('0')
                reserved = reservation(body)
                if len(encoded(body)) > config.max_context_bytes:
                    termination = 'context_limit'
                    event('context_limit',request_bytes=len(encoded(body)),limit=config.max_context_bytes,
                          truncated=False,omitted_bytes=0)
                    break
                if spent+unresolved+reserved > Decimal(str(config.max_cost)):
                    termination = 'cost_limit'
                    break
                attempts += 1
                unresolved = reserved
                save(folder,f'{attempts:02}-request.json',body)
                # Persist potential spend BEFORE dispatch, including killed processes.
                save(folder,'pending.json',dict(request=attempts,reserved_usd=str(reserved),status='dispatched'))
                event('request',request=attempts,stage='assessment' if finishing else 'decision',
                      available_choices=list(env.available),observed_evidence_ids=[o['id'] for o in env.observations],
                      request_sha256=sha256(encoded(body)).hexdigest(),reserved_usd=str(reserved),
                      final_reserved_usd=str(final_hold),completion_trigger=finish_trigger if finishing else None,
                      request_bytes=len(encoded(body)),estimated_input_tokens=len(encoded(body))+4096)
                env.delivered(attempts)
                save(folder,'observation_telemetry.json',env.telemetry)
                reply = provider(body,max(0.001,config.max_seconds-(clock()-start)))
                save(folder,f'{attempts:02}-response.json',reply)
                if type(reply) is not dict:
                    raise ValueError('Invalid provider response')
                if isinstance(reply.get('model'),str):
                    resolved_models.append(reply['model'])
                inp,out,cached = parse_usage(reply,body['max_completion_tokens'])
                total_input += inp
                total_output += out
                total_cached += cached
                spent += cost(inp,out,cached)
                unresolved = Decimal('0')
                save(folder,'pending.json',dict(request=attempts,status='accounted'))
                event('response',request=attempts,input_tokens=inp,output_tokens=out,cached_input_tokens=cached,accounted_cost_usd=str(spent))
                progress(f'Request {attempts}/{config.max_requests}: {inp} input, {out} output tokens; ${spent:.6f}')
                if spent > Decimal(str(config.max_cost)):
                    termination = 'cost_limit'
                    break
                if clock()-start >= config.max_seconds:
                    termination = 'time_limit'
                    break
                if reply['model'] != config.model:
                    termination = 'model_mismatch'
                    break
                choice = reply['choices'][0]
                if type(choice) is not dict or type(choice.get('message')) is not dict:
                    raise ValueError('Invalid choice')
                if choice.get('message',{}).get('refusal'):
                    termination = 'refusal'
                    break
                if choice['finish_reason'] != 'stop':
                    termination = 'incomplete_response'
                    break
                result = json.loads(choice['message']['content'])
                if finishing:
                    diagnostics = evidence_diagnostics(result,{o['id'] for o in env.observations})
                    save(folder,'assessment_diagnostics.json',diagnostics)
                    event('assessment_returned',diagnostics=diagnostics)
                    validate_assessment(result,{o['id'] for o in env.observations})
                    assessment = result
                    termination = finish_trigger
                    save(folder,'assessment.json',assessment)
                    break
                try:
                    investigation = validate_decision(result,required_state(investigation,completion_feedback),env.observations,env.available)
                except PrematureCompletion as exc:
                    completion_feedback = exc.feedback
                    save(folder,'completion_feedback.json',completion_feedback)
                    event('completion_rejected',request=attempts,feedback=completion_feedback,
                          reconsiderations_remaining=max(0,MAX_FINISH_RECONSIDERATIONS-finish_reconsiderations))
                    if finish_reconsiderations >= MAX_FINISH_RECONSIDERATIONS:
                        raise
                    finish_reconsiderations += 1
                    continue
                completion_feedback = None
                save(folder,'investigation.json',investigation)
                event('investigation_updated',request=attempts,investigation=investigation)
                decisions.append(result)
                event('decision',request=attempts,decision=result)
                save(folder,'decisions.json',decisions)
                if result['action']=='finish':
                    finishing = True
                else:
                    observation = env.observe(result['resource'])
                    event('observation',evidence_id=observation['id'],resource=observation['resource'])
                    progress(f'Observed {observation["id"]}: {observation["resource"]}')
                    save(folder,'observations.json',env.observations)
    except TimeoutError:
        termination = 'time_limit'
    except ProviderFailure as exc:
        termination = 'provider_error'
        failure = dict(type='ProviderFailure',http_status=exc.status,provider_code=exc.code)
    except (OSError,ValueError,KeyError,TypeError,IndexError) as exc:
        termination = 'invalid_response' if isinstance(exc,(ValueError,KeyError,TypeError,IndexError)) else 'transport_error'
        failure = dict(type=type(exc).__name__)
    except KeyboardInterrupt:
        termination = 'interrupted'
    finally:
        ended = now()
        metadata = dict(run_id=folder.name,started=started,ended=ended,model=config.model,
                        agent_commit=manifest['repository_commit'],agent_protocol=VERSION,finish_reconsiderations=finish_reconsiderations,resolved_models=resolved_models,
                        input_tokens=total_input if not unresolved else None,
                        output_tokens=total_output if not unresolved else None,
                        cached_input_tokens=total_cached if not unresolved else None,
                        accounted_input_tokens=total_input,accounted_output_tokens=total_output,
                        cost_usd=float(spent) if not unresolved else None,
                        accounted_cost_usd=float(spent),unresolved_reserved_usd=float(unresolved),
                        requests=attempts,termination=termination,duration_seconds=clock()-start,
                        assessment_complete=assessment is not None,failure=failure)
        event('termination',reason=termination,assessment_complete=assessment is not None)
        save(folder,'run.json',metadata)
        save(folder,'observations.json',env.observations)
        save(folder,'decisions.json',decisions)
        save(folder,'investigation.json',investigation)
        save(folder,'observation_telemetry.json',env.telemetry)
    from .evaluate import evaluate
    report = evaluate(assessment,env.observations,metadata,graph_audit=env.audit_graph())
    report['observation_representation'] = REPRESENTATION
    report['application_condition'] = env.condition
    report['delivery_diagnostics'] = dict(observed=len(env.observations),
        included_in_dispatched_requests=sum(bool(row['delivered_in_requests']) for row in env.telemetry),
        truncated_observations=0,termination=termination,
        note='Request inclusion records attempted dispatch, not provider receipt or model attention.')
    save(folder,'evaluation.json',report)
    progress(f'Termination: {termination}; assessment complete: {assessment is not None}')
    progress(f'Evaluation: {report["claim_counts"]}; facts {report["correct_fraction_of_all_facts"]:.1%}; '
             f'observation coverage {report["retrieval_fraction"]:.1%}')
    progress(f'Artifacts: {folder.resolve()}')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--live',action='store_true')
    mode.add_argument('--dry-run',action='store_true')
    parser.add_argument('--run',help='Unique run identifier (existing directories are never reused)')
    parser.add_argument('--max-requests',type=int,default=10)
    parser.add_argument('--max-cost',type=float,default=Config().max_cost)
    parser.add_argument('--max-seconds',type=float,default=180)
    parser.add_argument('--max-context-bytes',type=int,default=131072)
    parser.add_argument('--reasoning-effort',choices=('none','low','medium','high'),default='none')
    parser.add_argument('--decision-tokens',type=int,default=2000)
    args = parser.parse_args(argv)
    config = Config(max_requests=args.max_requests,max_cost=args.max_cost,max_seconds=args.max_seconds,
                    max_context_bytes=args.max_context_bytes,reasoning_effort=args.reasoning_effort,
                    decision_tokens=args.decision_tokens)
    check = subprocess.run([sys.executable,'-B','evaluation/check_control.py'],cwd=ROOT,
                           capture_output=True,text=True,timeout=20)
    if check.returncode:
        parser.error('Frozen control integrity check failed')
    print(check.stdout.strip())
    name = args.run or datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid4().hex[:8]
    if not name or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in name):
        parser.error('Use letters, numbers, underscores, and hyphens for --run')
    folder = ROOT/'results'/'agent'/name
    if folder.exists():
        parser.error('Run already exists; no request sent')
    if not args.live:
        env = Environment()
        env.observe('/')
        body = request_body(config,env,[])
        print(f'Dry run: {config.model}; {VERSION}; reasoning {config.reasoning_effort}; no API key read and no paid calls.')
        print(f'Limits: {config.max_requests} requests, ${config.max_cost:.2f}, {config.max_seconds:g}s')
        print(f'Initial evidence: e001 /; {len(env.available)} linked observations available.')
        print(f'First-request conservative reservation: ${reservation(body):.6f}')
        print(f'Recorded response bytes: request {len(encoded(body))}/{config.max_context_bytes}; '
              f'worst next final reservation ${final_reservation(config,env,[]):.6f}')
        print('Run the mocked suite: python3 -B -m unittest discover -s agent/tests -v')
        return 0
    key = os.environ.get('OPENAI_API_KEY')
    if not key and sys.stdin.isatty():
        key = getpass('OpenAI API key (hidden): ').strip()
    if not key:
        parser.error('Set OPENAI_API_KEY or run interactively for a hidden prompt')
    report = run(config,folder,live_provider(key))
    return 0 if report['metadata']['assessment_complete'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
