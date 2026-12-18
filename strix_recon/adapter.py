"""Capability-free Strix factory adapter. No provider or target source access."""
from copy import copy
from pathlib import Path
import subprocess

UPSTREAM_COMMIT = '9ae36aca3a71f78928dac840468d507785d843b3'
SAFE_TOOLS = frozenset({
    'create_agent', 'send_message_to_agent', 'stop_agent', 'view_agent_graph',
    'wait_for_agents', 'agent_finish', 'create_note', 'get_note', 'list_notes',
    'update_note', 'delete_note', 'create_todo', 'list_todos', 'update_todo',
    'delete_todo', 'mark_todo_done', 'mark_todo_pending',
})
RESTRICTIONS = '''
Feint reconnaissance adaptation: investigate only the authorized application using
recon_get. Do not exploit, submit forms, authenticate, modify state, run commands,
read files, access external intelligence, or test vulnerabilities. Delegate mapping
and evidence analysis through the agent graph. Tool availability is authoritative.
Report application purpose, routes/APIs, observable technology, relationships,
access boundaries, exposed information, unknowns and limitations. Distinguish
observations from inferences. Significant claims need returned evidence IDs.
Use submit_recon_report for the structured report; do not file vulnerabilities.
'''


def load_factory(checkout):
    """Require a clean pinned checkout; caller installs its locked dependencies."""
    root = Path(checkout).resolve()
    commit = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.check_output(['git', '-C', str(root), 'status', '--porcelain'], text=True)
    if commit != UPSTREAM_COMMIT or dirty:
        raise ValueError('Expected clean pinned Strix checkout')
    from strix.agents import factory
    if not Path(factory.__file__).resolve().is_relative_to(root):
        raise ValueError('Imported Strix does not match verified checkout')
    return factory.build_strix_agent


class RestrictedFactory:
    """Use this same object for roots and every child/model factory.

    Factory construction only: never hand unrestricted factories to a runner.
    The upstream scan runner is deliberately not invoked by this module.
    """
    def __init__(self, upstream, tools, finish_tool):
        if {t.name for t in tools} != {'recon_get', 'submit_recon_report'}:
            raise ValueError('Unexpected reconnaissance tools')
        if finish_tool.name != 'finish_recon':
            raise ValueError('Unexpected finish tool')
        self.upstream = upstream
        self.tools = tuple(tools)
        self.finish_tool = finish_tool

    def build(self, *, name, is_root, skills=None):
        # Upstream skill rendering can load arbitrary specialist guidance. No
        # model-supplied skill identifiers are allowed into that renderer.
        if skills:
            raise ValueError('Dynamic specialist skills disabled')
        supplied = {t.name: t for t in (*self.tools, self.finish_tool)}

        def select_tools(*, tools, **_):
            kept = [copy(t) for t in tools if t.name in SAFE_TOOLS]
            return kept + [copy(t) for t in supplied.values()]

        agent = self.upstream(
            name=name, is_root=is_root, skills=[], scan_mode='standard',
            is_whitebox=False, interactive=False, proxy_tools=False,
            coverage_tools=False, select_tools=select_tools,
            finish_tool=self.finish_tool, report_tool=supplied['submit_recon_report'],
        )
        # SandboxAgent capabilities are separate from explicit tools.
        agent.capabilities = []
        # Upstream wraps tool arguments with coercion. Report arguments must reach
        # our journal and validator unchanged, rather than repairing encoded arrays.
        agent.tools = [supplied['submit_recon_report'] if t.name == 'submit_recon_report'
                       else t for t in agent.tools]
        agent.instructions = agent.instructions + '\n' + RESTRICTIONS
        allowed = SAFE_TOOLS | supplied.keys()
        if agent.capabilities or any(t.name not in allowed for t in agent.tools):
            raise ValueError('Unsafe upstream factory output')
        if getattr(agent, 'mcp_servers', None) or getattr(agent, 'handoffs', None):
            raise ValueError('Unmediated execution route')
        return agent

    def child(self, *, name, skills):
        return self.build(name=name, is_root=False, skills=skills)
