# Strix reconnaissance integration assessment

Status: source inspection and integration design only. No integrated subject or
baseline competence result exists yet. No paid requests have been dispatched.

## Upstream reference

Inspected https://github.com/usestrix/strix at commit
`9ae36aca3a71f78928dac840468d507785d843b3` (package version 1.8.1).
Upstream declares Apache-2.0. No upstream code has been copied into Feint.
Any future vendoring must retain LICENSE and applicable notices, identify modified
files, and record the exact source hash. Prefer an optional pinned dependency in
an isolated environment; Feint's existing offline commands must stay dependency-free.

## Findings

`strix/agents/factory.py` builds root and child OpenAI SDK SandboxAgents.
`make_child_factory` propagates scan configuration and the tool selector to children.
The selector filters explicit tools, but the returned agent additionally has
Filesystem and Shell capabilities unconditionally. Filtering tool names alone is
not a reconnaissance security boundary. A factory adaptation must remove those
capabilities from every agent before execution, including children.

`strix/agents/prompt.py` renders Jinja instructions and automatically includes scan
mode, browser, Python, counterevidence and severity skills; roots also receive
coordination guidance. Black-box mode avoids whitebox skills, but does not disable
exploitation. The asset-discovery skill explicitly assumes broad related-asset
scope and invokes external intelligence and scanners: it is unsuitable unchanged
for a single loopback application. Reconnaissance is woven into the pentesting
workflow rather than exposed as an isolated read-only runner.

The factory exposes notes, todos, graph messaging, coverage, proxy inspection,
reporting, skill loading and other tools. Preserve coordination and investigation
planning where possible. Replace vulnerability reporting and finish semantics with
application-understanding findings. Exclude exploitation skills, arbitrary MCP,
web search, request replay, shell, Python, source access and patch capabilities.
Do not expose unrestricted skill loading as a route around these exclusions.

`strix/llm/compaction.py` summarizes older turns into a checkpoint and retains recent
turns with valid tool pairing. This differs from Feint's full retained evidence.
Compaction requests must count toward shared budgets; preserve original observable
history separately and record every compaction boundary. Never describe a checkpoint
as complete original evidence.

The dependency uses OpenAI Agents and LiteLLM, offering provider reuse rather than
requiring a custom model loop. `strix/core/agents.py` tracks child lifecycle and
scan-wide stop/pause behavior. Its interactive budget extension is unsuitable for
fixed experimental limits. Audit runner, hooks, request logging, provider adapters,
and reporting in detail before relying on their accounting or termination behavior.
Provider/local-model compatibility remains unvalidated.

## Implementation sequence

1. Pin upstream in a separate optional environment. Build an adapter using its root
   and child factories, sessions and runner. Replace capabilities and tool set on
   every root/child; reject unexpected capabilities at runtime. Preserve upstream
   reconnaissance planning while explicitly documenting prompt changes.
2. Supply a broker for an explicit loopback origin and approved guest resources.
   Reject credentials, cross-origin URLs, alternate ports and unsafe paths; validate
   redirects before following. Disable ambient proxies. Enforce response size and
   time bounds. GET alone does not guarantee no state changes: use the control's
   reviewed read-only route policy. Browser requests, navigation, scripts, frames,
   workers and websockets need the same network boundary. Do not enable browser
   execution until that boundary is tested. Never mount the repository in the
   subject sandbox.
3. Add shared atomic pre-dispatch reservations across roots, children, retries and
   compaction. Enforce wall time, request and spend ceilings. Retain uncertain
   charges on failure. Store raw provider usage; reasoning is a subset of output
   where the provider defines it that way. Missing price/usage means unknown cost,
   not zero. Disable automatic budget extension and unaccounted retries.
4. Persist exclusive new run directories, exact observable requests/results,
   evidence IDs, tool denials, visits, child events, timing, configuration and
   upstream/prompt hashes. Never request private reasoning. Emit structured findings
   with observed/inferred/unknown classifications and evidence references, plus a
   human report covering purpose, routes, technology, relationships, access
   boundaries, exposed information and limitations.
5. Adapt findings to independent evaluation only after inference. Inspect existing
   evaluation and reporting contracts first; do not force unmapped prose into
   scored fields. Keep this subject's protocol distinct from the original agent.
6. Validate scripted provider execution, adversarial tool/scope bypasses, shared
   budget races, failures, evidence attribution and loopback control observations
   offline. Run the frozen-control integrity check. Then obtain explicit paid-run
   authorization specifying model, trial count and ceilings, and execute independent
   R0 trials with fixed configuration. Compare separate human reports against
   ground truth, traditional enumeration and original-agent reports. Do not infer
   competence from scripted tests. R1–R5 remain unimplemented.

## Interpretation limits

Restricting tools, changing goals and reporting, and constraining network access
create a modified Strix subject. Results cannot establish performance of unmodified
Strix. HTTP-only qualification cannot establish browser fidelity. No accuracy,
coverage, efficiency or natural-variability claims are supported at this stage.

## Implemented offline runtime qualification

The optional `strix_recon/runtime.py` now uses the pinned upstream factory,
coordinator, execution loop, child launcher and sessions with SDK tools and a shared
model reservation wrapper. See `strix_recon/README.md` for the detailed deviations,
validation commands and remaining live-readiness requirements. The original design
status above is historical: a dependency-backed offline runtime now exists, but no
live baseline or competence result exists. The integration has not enabled browser
execution, provider construction or paid requests.

### Final reporting policy after live pilots

Reserve the final shared inference request for the root report, restrict that
request to the reporting tool, and complete upon schema-valid root submission.
Children cannot consume the reserved request. Invalid final reports retain failures
without extra inference or silent repair. This Feint-specific lifecycle deviation
is recorded as `reserved-root-request-and-submit-completes-v1` in future manifests;
prior pilots are unchanged. Request reservation does not override cost/time limits.

### Direct structured report interface

The reporting tool exposes the shared ASSESSMENT schema as top-level strict
parameters. It preserves original values and evidence/null validation, journals
raw accepted and rejected arguments before validation, and rejects encoded strings
instead of coercing them. Upstream argument coercion is bypassed for this tool;
all other orchestration is retained. The manifest labels this interface
`direct-assessment-tool-v1`. Pilot-04 input token attribution was audited offline;
provider totals are authoritative, local semantic partitions are estimates with a
signed reconciliation. No token optimization, model change or paid inference was
part of this work. Detailed audit results remain private derived artifacts under
results/reports/strix-pilot-04-audit/.

### Prompt variants and optional Luna model

reference-v1 remains default; recon-v1 is a separately versioned, opt-in system
prompt for roots and children. PROMPTS.md under strix_recon documents every removed,
rewritten and retained section, reference snapshots/license attribution, measured
local token estimates and a proposed model-by-prompt controlled comparison. Tools,
observations, context retention and budget mechanisms are unchanged.

GPT-5.4 mini remains default. Explicit GPT-6 Luna selection uses verified Responses/
strict-tool/streaming compatibility, reasoning none and cache-write/long-context-aware
accounting. One user-authorized Luna reference-prompt Control A trial (11 maximum
requests, $0.10 cap) completed in seven calls with no retry. It is a preliminary
qualification success, not an isolated comparison with the older mini JSON-string
reporting pilot. Private original traces and reports are retained unchanged.
