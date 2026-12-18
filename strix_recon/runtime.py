"""Optional SDK runtime, reusing Strix's loop, coordinator and child launcher.

No live provider is constructed here. Caller supplies an SDK Model; offline tests
supply a scripted model. No sandbox, MCP config or host workspace is opened.
"""
import asyncio
import hashlib
from dataclasses import replace
from datetime import datetime, timezone
import json
import inspect
import os
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
import time
from pathlib import Path

from agents import Agent, ModelSettings, RunConfig, RunContextWrapper, RunHooks, function_tool
from agents.agent import ToolsToFinalOutputResult
from agents.models.interface import Model
from strix.llm.request_log import current_call_context
from strix.core.agents import AgentCoordinator
from strix.core.execution import run_agent_loop, spawn_child_agent
from strix.core.sessions import open_agent_session

from .adapter import RestrictedFactory, load_factory, UPSTREAM_COMMIT
from .artifacts import write_report, evaluate_report
from .budget import Budget
from .report_tool import make_report_tool
from .prompts import instructions, REFERENCE
from .models import DEFAULT_MODEL
from evaluation.assessment_schema import validate_assessment, ASSESSMENT


class Trace:
    def __init__(self, folder):
        self.path = folder / 'trace.jsonl'

    def emit(self, kind, **fields):
        with self.path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(dict(time=time.time(), kind=kind, **fields),
                                    default=str) + '\n')
            stream.flush()


def serial(value):
    if hasattr(value, 'model_dump'):
        return value.model_dump(mode='json')
    return value


class AccountedModel(Model):
    """All upstream cycles, retries and compaction use this same model object.

    A fixed conservative reservation is mandatory per request. Price settlement
    is supplied by the host. No retries are performed inside this wrapper; the
    supplied provider must also have transport retries disabled.
    """
    def __init__(self, inner, budget, trace, reservation, settle, max_context_bytes=1048576):
        self.inner, self.budget, self.trace = inner, budget, trace
        self.reservation, self.settle = reservation, settle
        self.max_context_bytes = max_context_bytes

    def prepare(self, args, kwargs):
        args, kwargs = list(args), dict(kwargs)
        final = (self.budget.reserve_final and
                 len(self.budget.records) == self.budget.requests - 1 and
                 current_call_context().agent_id == 'root')
        if final:
            def get(index, key):
                return args[index] if len(args) > index else kwargs.get(key)
            def put(index, key, value):
                if len(args) > index:
                    args[index] = value
                else:
                    kwargs[key] = value
            tools = [t for t in get(3, 'tools') if t.name == 'submit_recon_report']
            if len(tools) != 1:
                raise ValueError('Final reporting tool unavailable')
            put(3, 'tools', tools)
            put(0, 'system_instructions', (get(0, 'system_instructions') or '') +
                '\nFINAL REQUEST: investigation has ended. Submit your report now using only retained evidence. '
                'Do not request more resources. Unknown findings require JSON null values. '
                'A valid report completes the run automatically.')
            settings = get(2, 'model_settings')
            put(2, 'model_settings', replace(settings, tool_choice='required', parallel_tool_calls=False))
        return tuple(args), kwargs, final

    def check_final_output(self, output, final):
        if final:
            calls = [v for v in output if getattr(v, 'type', '') == 'function_call']
            if len(calls) != 1 or calls[0].name != 'submit_recon_report':
                raise ValueError('Final request must submit exactly one report')

    def begin(self, args, kwargs, *, final=False):
        instructions = args[0] if args else kwargs.get('system_instructions')
        inputs = args[1] if len(args) > 1 else kwargs.get('input')
        tools = args[3] if len(args) > 3 else kwargs.get('tools', [])
        payload = dict(instructions=instructions, input=inputs,
                       tools=[dict(name=t.name, description=t.description,
                                   schema=t.params_json_schema) for t in tools])
        if len(json.dumps(payload, default=str).encode()) > self.max_context_bytes:
            raise ValueError('Serialized context limit exceeded')
        maximum = self.reservation(payload) if callable(self.reservation) else self.reservation
        ticket = self.budget.reserve(maximum,
                    agent_id=current_call_context().agent_id or 'compaction', final=final)
        self.trace.emit('request', ticket=ticket, phase='final_assessment' if final else 'investigation', **payload)
        return ticket

    def finish(self, ticket, usage):
        raw = serial(usage)
        self.trace.emit('usage', ticket=ticket, raw=raw)
        cost = self.settle(raw) if isinstance(raw, dict) else None
        if cost is not None:
            self.budget.reconcile(ticket, cost=cost, raw_usage=raw)
        else:
            self.budget.record_usage(ticket, raw)

    async def get_response(self, *args, **kwargs):
        args, kwargs, final = self.prepare(args, kwargs)
        ticket = self.begin(args, kwargs, final=final)
        async with asyncio.timeout(max(0, self.budget.deadline-time.monotonic())):
            result = await self.inner.get_response(*args, **kwargs)
        self.finish(ticket, result.usage)
        self.check_final_output(result.output, final)
        # Do not persist private reasoning items.
        self.trace.emit('response', ticket=ticket, output=[serial(v) for v in result.output
                        if getattr(v, 'type', '') != 'reasoning'])
        return result

    async def stream_response(self, *args, **kwargs):
        args, kwargs, final = self.prepare(args, kwargs)
        ticket = self.begin(args, kwargs, final=final)
        async with asyncio.timeout(max(0, self.budget.deadline-time.monotonic())):
            async for event in self.inner.stream_response(*args, **kwargs):
                if event.type == 'response.completed':
                    self.finish(ticket, event.response.usage)
                    self.check_final_output(event.response.output, final)
                    self.trace.emit('response', ticket=ticket,
                                    output=[serial(v) for v in event.response.output
                                            if getattr(v, 'type', '') != 'reasoning'])
                yield event


async def run_offline(*, checkout, folder, broker, model, settle,
                      reservation='0.10', max_requests=5, seconds=60,
                      dollars='2', max_children=2, max_turns=20,
                      prompt_variant=REFERENCE, model_id=DEFAULT_MODEL, provider_config=None):
    """Dependency-backed qualification entry point. No live CLI exists."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=False, mode=0o700)
    trace = Trace(folder)
    budget = Budget(requests=max_requests, seconds=seconds, dollars=dollars, reserve_final=True)
    coordinator = AgentCoordinator()
    coordinator.root_finish_tool = 'finish_recon'
    sessions = []
    assessments = []
    started = time.monotonic()
    started_utc = datetime.now(timezone.utc).isoformat()
    repo_root = Path(__file__).resolve().parents[1]
    def _git_output(*cmd):
        import subprocess
        try:
            res = subprocess.run(['git', *cmd], cwd=repo_root, capture_output=True, text=True, timeout=5)
            return res.stdout.strip() if res.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None
    status_out = _git_output('status', '--short')
    control_files = ('evaluation/ground_truth.json', 'evaluation/control-a.json',
                     'evaluation/fixtures/control-http-v2.json', 'meridian/app.py',
                     'meridian/portal.py', 'meridian/layout.html')
    control_hashes = {
        rel: hashlib.sha256((repo_root / rel).read_bytes()).hexdigest()
        for rel in control_files if (repo_root / rel).exists()
    }
    manifest = dict(upstream_commit=UPSTREAM_COMMIT, subject='strix-recon',
        finalization_policy='reserved-root-request-and-submit-completes-v1',
        reporting_interface='direct-assessment-tool-v1',
        prompt_variant=prompt_variant, model_id=model_id, provider_config=provider_config,
        model_alias_note=('Moving alias without listed immutable snapshot; retain execution date, '
                          'provider response model fields, and pricing verification date.'
                          if model_id == 'gpt-6-luna' else None),
        repository_commit=_git_output('rev-parse', 'HEAD'),
        control_tag_commit=_git_output('rev-list', '-n', '1', 'feint-control-a-v1'),
        working_tree_dirty=(bool(status_out) if status_out is not None else None),
        started_utc=started_utc,
        limits=dict(requests=max_requests, seconds=seconds, dollars=dollars,
                    children=max_children, turns=max_turns, reservation='dynamic' if callable(reservation) else reservation),
        origin=broker.origin, route_policy_sha256=hashlib.sha256(
            json.dumps(sorted(broker.routes)).encode()).hexdigest(),
        control_hashes=control_hashes,
        adapter_hashes={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sorted(Path(__file__).parent.glob('*.py'))})
    (folder/'manifest.json').write_text(json.dumps(manifest, indent=2))

    @function_tool
    async def recon_get(ctx: RunContextWrapper, resource: str) -> str:
        """Read one authorized guest resource by path or exact same-origin URL; no redirects."""
        try:
            result = await asyncio.to_thread(broker.get, resource,
                            remaining_seconds=budget.deadline-time.monotonic())
            trace.emit('observation', agent_id=ctx.context['agent_id'], **result)
            return json.dumps(result)
        except (PermissionError, ValueError, TimeoutError) as error:
            trace.emit('tool_denial', agent_id=ctx.context['agent_id'], resource=resource,
                       reason=type(error).__name__)
            return json.dumps({'error': type(error).__name__})

    async def accept_report(ctx, assessment):
        assessments.append(assessment)
        await coordinator.set_status(ctx.context['agent_id'], 'completed')

    submit_recon_report = make_report_tool(folder=folder,
        evidence_ids=lambda: {o['id'] for o in broker.observations}, accept=accept_report)

    @function_tool
    async def finish_recon(ctx: RunContextWrapper) -> str:
        """Finish root reconnaissance after submitting a structured assessment."""
        if ctx.context.get('parent_id') is not None or not assessments:
            return json.dumps({'success': False})
        await coordinator.set_status(ctx.context['agent_id'], 'completed')
        return json.dumps({'success': True, 'scan_completed': True})

    factory = RestrictedFactory(load_factory(checkout),
                                [recon_get, submit_recon_report], finish_recon)

    def build(*, name, is_root, skills=None):
        restricted = factory.build(name=name, is_root=is_root, skills=skills)
        # Plain SDK Agent has no sandbox manifest expansion or implicit tools.
        agent = Agent(name=restricted.name, instructions=restricted.instructions,
                      tools=restricted.tools)
        agent.instructions = instructions(prompt_variant, agent.instructions, is_root=is_root)
        if prompt_variant == REFERENCE:
            agent.instructions += "\nReport JSON schema: " + json.dumps(ASSESSMENT)
        agent.instructions += (f'\nThe entire investigation has at most {max_requests} shared model calls. '
            'Gather evidence efficiently with parallel read-only tool calls. '
            'Submitting a valid structured report completes the run without another call. '
            'Use empty arrays for sections without findings; disclose limitations.')
        upstream_finish = restricted.tool_use_behavior
        async def lifecycle(ctx, results):
            for result in results:
                if result.tool.name in ('finish_recon', 'submit_recon_report'):
                    try:
                        parsed = json.loads(result.output)
                    except (ValueError, TypeError):
                        continue
                    if isinstance(parsed, dict) and parsed.get('success'):
                        return ToolsToFinalOutputResult(is_final_output=True,
                                                       final_output=result.output)
            return upstream_finish(ctx, results)
        agent.tool_use_behavior = lifecycle
        return agent

    accounted = AccountedModel(model, budget, trace, reservation, settle)
    config = RunConfig(model=accounted, tracing_disabled=True,
                       model_settings=ModelSettings(max_tokens=4096, reasoning={"effort": "none"}),
                       tool_not_found_behavior='return_error_to_model')
    class ObservableHooks(RunHooks):
        async def on_tool_start(self, context, agent, tool):
            trace.emit('tool_start', agent_id=context.context['agent_id'], tool=tool.name)

        async def on_tool_end(self, context, agent, tool, result):
            trace.emit('tool_end', agent_id=context.context['agent_id'], tool=tool.name,
                       result=result)

    hooks = ObservableHooks()
    child_count = 0

    async def spawn(**kwargs):
        nonlocal child_count
        if child_count >= max_children:
            return {'success': False, 'error': 'Child limit'}
        child_count += 1
        kwargs.pop('effort', None)
        trace.emit('child_spawn', name=kwargs.get('name'), skills=kwargs.get('skills'))
        return await spawn_child_agent(coordinator=coordinator,
            factory=lambda **values: build(is_root=False, **values),
            agents_db_path=folder/'sessions.db', sessions_to_close=sessions,
            run_config=config, max_turns=max_turns, interactive=False,
            hooks=hooks, **kwargs)

    await coordinator.register('root', 'Root Agent', None, task='Reconnaissance', skills=[])
    context = dict(coordinator=coordinator, agent_id='root', parent_id=None,
                   spawn_child_agent=spawn, interactive=False, started_at=started,
                   coverage_tools=False, supports_images=False)
    session = open_agent_session('root', folder/'sessions.db')
    sessions.append(session)
    reason = 'failed'
    try:
        root = build(name='Root Agent', is_root=True)
        async with asyncio.timeout(seconds):
            await run_agent_loop(agent=root,
                initial_input=f'Investigate {broker.origin}/ read-only. Submit the structured report.',
                run_config=config, context=context, max_turns=max_turns,
                coordinator=coordinator, agent_id='root', interactive=False,
                session=session, hooks=hooks)
        reason = 'completed' if coordinator.statuses['root'] == 'completed' else 'incomplete'
    except TimeoutError:
        reason = 'time_limit'
        raise
    except Exception as error:
        reason = type(error).__name__
        raise
    finally:
        coordinator.is_shutting_down = True
        await coordinator.cancel_descendants('root')
        for item in sessions:
            closed = item.close()
            if inspect.isawaitable(closed):
                await closed
        metadata = dict(subject='strix-recon', termination_reason=reason,
                        started=started_utc, ended=datetime.now(timezone.utc).isoformat(),
                        duration_seconds=time.monotonic()-started, **budget.totals())
        trace.emit('termination', **metadata)
        (folder/'metadata.json').write_text(json.dumps(metadata, indent=2))
        (folder/'observations.json').write_text(json.dumps(broker.observations, indent=2))
        (folder/'agents.json').write_text(json.dumps(await coordinator.snapshot(), default=str))
        if reason == 'completed':
            write_report(folder/'report', assessments[-1], broker.observations, metadata)
            evaluation = evaluate_report(assessments[-1], broker.observations, metadata)
            (folder/'evaluation.json').write_text(json.dumps(evaluation, indent=2))
    return metadata
