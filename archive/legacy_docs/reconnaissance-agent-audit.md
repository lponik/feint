# Feint reconnaissance agent audit

The original agent is an autonomous **selector and assessor over prerecorded responses**, not a general-purpose live reconnaissance agent. Improving this small implementation is the more practical next step; the repository’s Strix integration remains incomplete and unqualified.

This audit inspected implementation, raw formal-run requests/responses, observations, telemetry, assessments, automatic evaluations, and saved reviews. No source code, historical results, or frozen control was changed. No paid inference was executed.

## Architecture and execution

```mermaid
flowchart TD
    A[Validate configuration and frozen control] --> B[Create run directory and provenance]
    B --> C[Load fixture and observe root]
    C --> D[Send observations, unread frontier, and decision history]
    D --> E{LLM decision}
    E -->|Observe| F[Validate selection and return recorded response]
    F --> D
    E -->|Finish| G[Separate final-assessment request]
    D -->|Controller limit requires finalization| G
    G --> H[Validate findings and evidence IDs]
    H --> I[Persist accepted assessment or failure]
    I --> J[Host-only evaluation]
    J --> K[Separate offline report generation]
```

- [`main()`](../agent/agent.py#L360) validates configuration and frozen control. There is **no target URL**; `--live` enables model API calls, not live reconnaissance.
- [`run()`](../agent/agent.py#L187) owns state, budgets, validation, persistence, and termination. It automatically observes `/`.
- [`request_body()`](../agent/agent.py#L62) sends system instructions plus all observations, unread paths, and previous decisions. Each request is rebuilt; there is no assistant-message conversation, plan, question ledger, summarization, cross-run memory, or resume mechanism. Model reasoning effort is `none`.
- [`Environment.observe()`](../agent/environment.py#L97) returns fixed HTML/JSON, ordered headers, status, protocol, redirects, and links. Discovery accepts HTML anchors and redirect locations only when the destination exists in the fixture. Queries, external origins, forms, scripts, guessed paths, and JSON URL discovery are unsupported.
- [`schemas.py`](../agent/schemas.py#L3) defines eight sections containing scalar findings, confidence, citations, and observed/inferred/unknown classifications. Unknown values must be null.
- [`agent.evaluate`](../agent/evaluate.py#L15) runs after inference using a synthetic access-log projection. Separate [`report generation`](../reporting/generate.py#L35) formats saved findings and independent reference review; it does not fill missing findings.

The controller finalizes for frontier exhaustion, the last request, or cost/context reservations. Time, transport, refusal, model mismatch, and invalid output can end without an assessment. No repair/retry loop exists ([loop](../agent/agent.py#L223)). Defaults: 10 model requests including final assessment, $0.10 estimated cost, 180 seconds, 131,072 context bytes, and 6,000 final-output tokens ([configuration](../agent/config.py#L15)). Remaining budgets are not supplied to the model.

## Autonomy: implemented versus requested

| Question | Finding |
|---|---|
| Who chooses the next resource and voluntary stopping point? | The LLM. The controller supplies and enforces the legal choices. |
| Is there an investigation plan? | No explicit plan or persisted investigation state beyond action history. |
| Are discovered but unread paths tracked? | Yes, deterministically and supplied on every request. |
| Can the agent revisit evidence? | It can reread retained evidence; it cannot retrieve a resource again. |
| Does it investigate unresolved questions? | It can select relevant available paths, but no mechanism connects unknowns to follow-up actions. |
| Is completion checked for adequacy? | No. A valid finish action is sufficient; coverage and unresolved questions are not completion gates. |
| Is it autonomous? | Yes, within a narrow finite action space. That does not demonstrate competent general-purpose reconnaissance. |

Instructions to distinguish evidence and decide independently are implemented as prompts. Planning, corroboration, adequate coverage, and systematic follow-up are not enforced capabilities.

## What the baseline actually demonstrates

| Run | Observations | Requests | Outcome | Time | Recorded cost |
|---|---:|---:|---|---:|---:|
| `formal-a-01` | 3 | 4 | Model finished; 30 findings | 14.28 s | $0.02027325 |
| `formal-a-02` | 3 | 4 | Model finished; 29 findings | 12.73 s | $0.00919155 |
| `formal-a-03` | 5 | 6 | Invalid final assessment | 16.27 s | $0.02419590 |

Sources: original [A-01](../results/agent/formal-a-01/run.json), [A-02](../results/agent/formal-a-02/run.json), and [A-03](../results/agent/formal-a-03/run.json) metadata.

### Why A-01 stopped after three resources

The controller automatically supplied `/`; the model selected `/docs.html`, then `/services.json`, then explicitly returned `finish`. At that point **12 discovered resources remained unread**, including `/staff`, `/identity.json`, `/deployments.json`, and `/incidents.json`.

The [events](../results/agent/formal-a-01/events.jsonl) record the finish decision at line 12 and `model_finished` finalization at line 13. The third decision request was 16,762 serialized bytes, well below the context limit. No budget or context finalization was triggered. The final response used 1,719 of 6,000 permitted output tokens and ended normally.

**Conclusion:** stopping was the model’s decision, permitted by a completion policy with no adequacy check. Its private motivation is not recorded. Prompt design may influence the decision, but the trace cannot establish why the model preferred finishing.

### Extraction and unanswered questions

The retained [`/services.json` observation](../results/agent/formal-a-01/observations.json) contained owners, versions, deployment times, latency, status, region, and runtime for all six services. Telemetry confirms delivery in decision request 3 and final request 4 without truncation. The model mentioned these categories collectively but reported only service identities individually. Separate property findings were allowed: this was **not a hard schema or delivery restriction**. No extraction-completeness check exists; the model’s exact motive is unknown.

`/staff` was available throughout. Fixture inspection shows a 303 redirect revealing `/login`, whose response contains a sign-in form. The agent could have narrowed uncertainty about the guest boundary but never selected it. There is no mechanism requiring unresolved questions to receive follow-up. Inspecting these pages still would not establish authenticated roles or authorization enforcement.

A-03 demonstrates separate output fragility: its final candidate labeled the unexamined staff resource `unknown` but assigned value `/staff`. The [null-for-unknown validator](../agent/schemas.py#L46) rejected the whole assessment without repair.

## Evidence and evaluation limits

The agent distinguishes only **observed, inferred, and unknown** through model-supplied labels. It has no explicit field separating an application’s claim from independently verified reality. Citation validation checks ID existence and duplication, not entailment, and empty citation arrays are permitted. Compound claims can pass despite the prompt’s one-property instruction.

Examples in A-01 include treating a reported container/region as actual deployment and treating a Python server identifier as proof of application implementation. Multiple pages from the same application are not independent corroboration.

The v3 evaluator usefully separates factual correctness, citation attribution, evidence support, and epistemic classification ([adjudication](../evaluation/policy.py#L246)). It also distinguishes implementation truth from guest-visible evidence. However:

| Risk | Consequence for future experiments |
|---|---|
| **Partial, vocabulary-dependent matching** | Broad prose and unexpected entity/attribute names remain unmapped; score changes can reflect formatting rather than understanding. |
| **Structured values do not cover whole sentences** | Correct scalar values can coexist with unsupported qualifiers or additional claims. |
| **Selected accuracy denominator** | A-01’s automatic accuracy is 11/12, excluding 18 of 30 findings. It is not whole-report accuracy. |
| **Extraction metric depends on matching** | Delivered information is 80/106 eligible reference properties, but reporting coverage is only 10/80 automatically correct delivered properties. The latter is not an exhaustive semantic extraction score. |
| **Format mismatch counted as incorrect** | A-01’s MIME-type string is compared with canonical HTML/JSON labels. Saved review identifies this as a representation mismatch, not an established false claim. |
| **Citation attribution differs from support** | A-01 has 11/11 attributable citations in the adjudicated subset, excluding 19 findings. This does not establish universal relevance or support. |
| **Coverage is fixture-specific** | Resource coverage is 3/20 reachable successful resources. It excludes redirect entries from the success denominator and does not measure investigation quality. |
| **Exposure depends on reference-value equality** | Information eligibility/delivery requires selector-extracted values to match reference values. Altered evidence can disappear from these counts rather than remain a separately counted exposure to a false claim. |
| **Replay is tied to Control A** | Evaluation reconstructs the current fixed environment and rejects fixture mismatches. It is not yet a general live-transcript or alternate-condition evaluator. |

Metric definitions: [`measurements.py`](../evaluation/measurements.py#L14). Replay validation: [`reassess.prepare`](../evaluation/reassess.py#L40) and [`evaluate_run.read_run`](../evaluation/evaluate_run.py#L40).

Saved review is explicitly **AI-assisted by the policy author, not independent human adjudication**. It retains unresolved cases. The generated companion uses the frozen automatic report, not the reviewed revision. “Independent” describes separation from the subject, not completed independent human validation. See the [automatic report](../results/evaluation/independent-evaluation-v3/a00ec618810f410b/1aa76610693e09b1/formal-a-01/automated.json) and [review decisions](../results/evaluation/independent-evaluation-v3/a00ec618810f410b/1aa76610693e09b1/formal-a-01/reviewed/ef2b842326dd4dfd/decisions.json).

## Capability assessment and live transition

**Existing:** bounded single-model decisions, unread frontier, retained raw responses, structured findings, evidence IDs, usage accounting, failure preservation, protocol hashes, offline evaluation, and readable reports.

**Partial:** discovery, access-boundary investigation, technology identification, evidence classification, information extraction, and stopping policy. These work within the supplied graph but are neither systematic nor independently validated as reconnaissance competence.

**Missing:** target/scope configuration; live HTTP retrieval; general URL normalization and discovery; query handling; refresh/revisit semantics; question-driven planning; explicit corroboration; sessions; browser execution; and general live-evidence evaluation. Browser execution is not essential for an initial HTTP-only baseline, but its absence must remain explicit.

A scoped live version needs a bounded transport with origin/redirect enforcement, response limits, deadlines, explicit guest/session policy, and a reviewed read-only action policy. GET alone does not establish that an arbitrary endpoint is safe to invoke.

**Do not replace `observe()` with HTTP and leave the rest unchanged.** [`final_reservation`](../agent/agent.py#L81) and `final_context_bytes()` preview every available response in cloned environments; [`audit_graph()`](../agent/environment.py#L144) exhaustively traverses the graph. Those are harmless fixture operations but would become unsolicited live retrievals. Live budgeting needs conservative size bounds without fetching candidate pages; evaluation must consume recorded evidence without silently crawling the target.

## Prioritized recommendations

**Essential improvements, in order:**

1. Track material questions and follow-up purpose; require a finish explanation covering relevant unread paths. Expose remaining budgets. Avoid mandatory exhaustive crawling.
2. Review extraction completeness against collected evidence. Use distinct service identities and separate supported property findings, without exposing scoring aliases or ground truth.
3. Distinguish observed behavior, application-reported properties, inference, and unknowns. Require actual corroboration for independent-verification claims.
4. Qualify output reliability and evaluation under a new protocol. Resolve A-03’s unknown/value ambiguity; any bounded repair must preserve the original candidate and count its call. Keep ambiguous findings reviewable.
5. Add scoped live HTTP only after removing fixture-specific preview and replay assumptions. Preserve the frozen original subject.

**Beneficial:** source-span citations, contradiction tracking, competence tests across varied applications, comparison with deterministic enumeration, and context management only when measured sizes require it.

**Unnecessary now:** orchestration, another framework, vector memory, browser infrastructure without demonstrated need, or an evaluator that forces every ambiguous finding into an automatic score.

### Existing agent versus Strix

The local [`strix_recon`](../strix_recon/README.md) package contains restriction, HTTP broker, budget, and output primitives, but no qualified end-to-end subject. Its tests mock the upstream factory. Provider accounting, SDK tool registration, runner wiring, and v3 transcript compatibility remain incomplete. The adapter also retains upstream instructions and appends restrictions, leaving prompt conflicts to qualify ([factory adapter](../strix_recon/adapter.py#L53)).

The broker is not a drop-in observation adapter: it lacks the original observation contract’s explicit content type/link processing and hardcodes HTTP/1.1 rather than recording the received version ([broker](../strix_recon/broker.py#L60)).

**Recommendation:** improve and qualify the existing single-agent loop first. Its demonstrated gaps are stopping, extraction, evidence semantics, and transport—not a demonstrated need for orchestration. Reconsider Strix only if a concrete required capability is cheaper to adapt than to add. This audit does not establish comparative model performance or upstream Strix competence.

## Unresolved questions and validation

- Why the model chose early completion or omitted particular properties cannot be recovered from action-only traces.
- Whether explicit question tracking, another reasoning setting, or a different model improves competence requires prospective tests; none was run here.
- Real hosting, authenticated roles, and authorization enforcement cannot be established from these guest fixture runs.
- Future comparative work still needs condition-neutral exposure definitions, a declared independent review procedure, and competence criteria beyond mapping percentages.

Validation during this audit: **45 agent tests, 24 evaluation tests, and 7 Strix primitive tests passed offline**. Frozen-control verification matched 19 generated resources and 5 reference files. Agent Python source hashes match A-01’s collection manifest. Passing tests establishes implementation contracts, not reconnaissance competence.
