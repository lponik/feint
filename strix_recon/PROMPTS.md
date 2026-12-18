# Versioned reconnaissance prompt

The default remains `reference-v1`: the pinned upstream Strix root/child renderer,
Feint restrictions, report-schema appendix and existing budget completion suffix.
The exact root prompt used for the authorized Luna trial (11-call configuration)
is retained in prompt-reference/root-reference-v1.txt with its SHA-256 manifest.
Children continue to use the pinned renderer's child configuration. This reference
fixture is for regression/audit, not an additional model-visible input.

`recon-v1` is opt-in through `--prompt recon-v1`. It replaces system instruction
content for both roots and children with prompts.RECON_TEXT and a role directive,
plus the unchanged budget completion suffix. It keeps every existing tool, including
notes, todos, spawning, graph inspection, messages, waiting and stop capabilities.
It does not change observations, context retention, execution budgets, final-request
reservation, evidence validation, structured report arguments or model settings.
No paid run of recon-v1 has been performed. It preserves upstream investigation
concepts but is a materially changed prompt protocol, not unchanged Strix behavior.

## Section disposition

The following covers all top-level reference sections, specialized sub-sections and
Feint additions. Counts are o200k_base local estimates for a single reference root
request, not provider billing. Sections listed under specialized_knowledge are
counted individually; their wrapper adds formatting only. Rows are not independent
causal savings estimates: rewritten concepts can appear in the new prompt.

| Original section | Tokens | Disposition and reason |
|---|---:|---|
| root_agent_directive | 294 | Modified: autonomous application-understanding goal replaces vulnerability-discovery mission |
| core_capabilities | 37 | Modified: only authorized observations and existing graph/planning tools described |
| communication_rules | 583 | Modified: concise evidence-based reports and relevant inter-agent messages retained; pentest output rules removed |
| execution_guidelines | 4,781 | Modified: autonomous planning, link/API exploration and independent read batching retained; attack/tool/sandbox workflows removed |
| vulnerability_focus | 384 | Removed: vulnerability classes and exploitation priorities are outside reconnaissance |
| multi_agent_system | 2,275 | Modified: focused delegation, graph checks, non-overlap, evidence sharing and shared budgets retained; attack-specialist hierarchy removed |
| environment | 492 | Modified: inert evidence, authorized guest scope and denials replace container/shell/environment instructions |
| specialized_knowledge wrapper | formatting | Removed: retained concepts integrated directly, no bundled skill instructions |
| standard scan mode | 780 | Modified: discovery/planning retained; business-logic testing, exploitation, chaining and vulnerability-report phases removed |
| agent_browser | 4,758 | Removed: browser capabilities and browser CLI unavailable |
| python | 1,025 | Removed: Python and shell execution unavailable |
| counterevidence | 1,769 | Modified: contradiction checks, uncertainty, missing-data discipline and source-vs-inference distinction retained; exploit-candidate closure rules removed |
| severity_calibration | 1,152 | Removed: severity/CVSS and vulnerability acceptance rubrics outside goal |
| root_agent | 1,243 | Modified: coordinator/synthesis duties retained; threat modeling and attack-specialist assignments removed |
| available_skills | 2,524 | Removed: dynamic skill loader unavailable; existing child restrictions still enforced programmatically |
| cache_point delimiter | formatting | Removed from opt-in variant; no context cache/summarization policy is introduced |
| Feint restrictions | included in total | Retained in substance: read-only target scope, no authentication or state changes, evidence citation, uncertainty, application-report goal |
| Report JSON schema appendix | about 1,488 with suffix | Removed schema prose: existing strict FunctionTool supplies actual schema; null/evidence semantics remain explicit |
| Budget completion suffix | included above | Retained unchanged for both variants; common final-only directive and execution gate remain unchanged |
| Root/child role selection | role-specific | Retained: root owns final report, children complete through agent_finish |

A measured 11-call root reference instruction string is 108,543 characters and
approximately 23,967 local tokens. The recon-v1 string with the same completion
suffix is approximately 639 local tokens: around 23,328 fewer (97.3%) in system
instructions alone. Tool definitions and retained evidence are unchanged, so this
is not a 97.3% total-token or dollar saving. Cached replay and changed investigation
trajectories affect actual costs. Future reports should record model, prompt version,
source hashes, and rendered request text rather than pool these protocols.

## Model configuration

Default: gpt-5.4-mini-2026-03-17. Optional: gpt-6-luna. Both use OpenAI Responses,
strict function schemas, streaming, 4096 maximum output tokens, reasoning none,
no transport retries, no ambient proxies, and a shared accounted model across roots
and children. The default prompt and default model are unchanged. CLI options are
`--model`, `--prompt`, `--max-requests` and `--max-cost`; configuration is recorded
in each new manifest. Existing pilot folders are never reused.

Verified 2026-12-18 at https://developers.openai.com/api/docs/models/gpt-6-luna and
https://developers.openai.com/api/docs/pricing : Luna's identifier is gpt-6-luna;
no immutable snapshot is listed. It supports Responses, streaming, function calling,
structured outputs and reasoning none. Context is 1,050,000 tokens; maximum output
128,000 (the adapter stays at 4096). Standard short-context rates per million are
$0.10 input, $0.01 cached input, $0.125 30-minute cache writes, $0.25 12-hour writes,
and $0.50 output. Above 272000 input tokens, input/cache rates double and output
is $0.75. Regional and nonstandard service tiers are not configured. Model selection
is explicit and never falls back to another provider/model on errors.

Cost settlement includes raw cache-write counts without double counting cached
input or reasoning. Conservative reservations assume no cache-read discount and
bound all input at the highest applicable write rate; context/output checks remain
pre-dispatch. Provider usage and pricing assumptions are preserved separately from
invoice claims. Unknown usage retains reservations and unknown total cost.

## Proposed controlled comparison — no additional runs authorized

Use a 2x2 design with model (pinned mini / recorded Luna identifier) and prompt
(reference-v1 / recon-v1), keeping the corrected direct report schema constant in
all four cells. Hold Control A, broker policy, tool definitions/order, observation
format, full context retention, reasoning none, 11 shared requests, 4096 output,
180 seconds and $0.10 shared spend cap fixed. Record any cost-cap truncation as a
failure; do not extend a cell's budget. Use independently named fresh trials and
fresh application state, predeclare repeated trial counts, randomize execution
order, and record cache hits rather than attributing warm-cache costs to the model.

Within each model compare reference versus recon to estimate prompt effects;
within each prompt compare mini versus Luna to estimate model effects. Examine
interactions, not only pooled means. Assess original human reports with condition-
blinded independent factual/evidence review, retrieved and mentioned resources,
uncertainty discipline, rejected-submission frequency, token/cost/time, and failures.
Ground truth remains host-only after inference. Do not expand normalization to force
coverage. The earlier mini pilot used the old JSON-string report tool, so it is a
historical descriptive comparator, not a clean control for the corrected interface.
A fresh mini-reference trial would be needed for an isolated model comparison.
Multiple trials are needed to establish variability; one Luna success is a pilot.

The child reference fixture is also retained: approximately 22,373 local tokens
versus 645 with recon-v1 and the same suffix (about 21,728 fewer, 97.1%). Both
snapshots carry upstream Apache-2.0 attribution and record hashes; they are not
additional instructions delivered alongside the configured prompt.

Offline qualification passed 28 tests, including both prompt variants through
actual mocked Strix root/child orchestration and reporting, reference identity,
model default preservation, Luna cache-write/long-tier arithmetic and conservative
context checks. Frozen control integrity passed. The authorized Luna reference
trial completed; detailed descriptive results and confounds are kept separately
in results/reports/strix-luna-comparison/comparison.md.
