# Single-agent assessment runtime

The working agent uses `investigation-v2-phase1-r2`: one model selects discovered unread
resources, maintains investigation state, and produces a separate final assessment.
The original subject remains preserved at `feint-baseline-a-v1`
(`7dd5da8a43cb95cb9735e3a90cd951f63e798b3f`). Historical run directories and frozen
control/reference files are unchanged. This is a new, unqualified protocol; do not
pool its results with the original series or claim general reconnaissance competence.

## Offline commands

```sh
python3 -B -m agent.agent --dry-run
python3 -B -m agent.agent --dry-run --reasoning-effort low --decision-tokens 3000
python3 -B -m agent.preflight
python3 -B -m unittest discover -s agent/tests -v
python3 -B evaluation/check_control.py
```

Dry runs do not read credentials, create results, or invoke inference. Paid execution
requires explicit authorization for named trials and limits. `--live` means live
model inference against prerecorded responses; there is still no live target URL,
HTTP reconnaissance client, browser, authentication action, or shell tool.
Run IDs must be unique; existing directories are never reused. Only the pinned model
is accepted. Its pricing table is a repository accounting assumption, not a current
price verification or provider billing guarantee.

## Investigation contract

Six neutral objectives cover identity/purpose, resources/APIs, observable technology,
architecture/operations, access boundaries, and security characteristics. No
application names, fixed paths, technologies, scoring aliases, answer key, condition
labels, or expected facts are supplied through objectives or instructions.

Every decision includes:

- An `observe` or `finish` action, intended purpose, and objective/question IDs.
- Updated objective status, evidence references, and concise progress summaries.
- Material questions with stable IDs, candidate discovered resources, and an open,
  answered, or explicitly deferred status. Answered questions require citations;
  deferred questions require explanations. Prior questions cannot silently disappear.
- For voluntary completion, a reason, unresolved-question review, and dispositions
  for the unread frontier. Paths may be grouped under a shared reason. All objectives
  must be satisfied or explicitly limited, and no material question can remain open.
  Each deferred question also identifies its best unread follow-up, expected
  information, whether the answer could change the assessment materially, and why
  deferral is justified. Material follow-ups block voluntary completion. Unread
  redirect destinations linked to deferred material questions must be examined;
  a redirect is not proof that reading the destination requires credentials.

The model chooses resource priorities and decides whether additional investigation
is useful. The controller does not prescribe paths or require exhaustive crawling.
Validation enforces consistency and explicit justification, not semantic adequacy:
a plausible but weak nonmateriality judgment can still pass. The redirect and
material-follow-up guards reject specific actionable premature finishes. These are observable
operational summaries, not private reasoning or a chain of thought.

Investigation state is bounded to six objectives, eight retained material questions,
400-character objective summaries, and 12,288 serialized bytes per decision.
Completion summaries now allow 1,600 characters, unread-resource explanations
1,200, and question explanations 800; nothing is silently clipped. Concise complete
sentences must still fit the shared decision-byte and completion-token limits. These limits keep
state/history reservations finite; they can constrain long investigations and need
qualification. State persists during and after a run, but interrupted-run resume,
question deletion, cross-run memory, and context compaction are not implemented.

## Context and evidence

The model receives full prior responses, the existing unread frontier, current state,
and purpose-linked action history. State snapshots are sent once rather than being
duplicated in each historical action. Full accepted snapshots remain in host artifacts.
Remaining request slots, estimated spend, seconds, and the context cap are supplied
before each dispatch. Budgets reserve a separate final assessment; conservative
reservations may finalize earlier than the visible remaining totals suggest.

All evidence remains original inert HTML/JSON plus ordered recorded response metadata.
Only linked/redirect-discovered fixture paths are selectable; each can be retrieved
once. Prior evidence remains readable in later requests. No scripts execute and
redirect destinations require separate selection. Fixture capture controls Date;
Server describes the capture interpreter, not production hosting.

## Limits, completion, and failures

Defaults are ten model requests including the final report, $0.25 estimated cost,
180 seconds, and a 131,072-byte local input cap. Decision output now allows 2,000
completion tokens; final assessment allows 6,000. `--decision-tokens` configures the
former. `--reasoning-effort` accepts `none` (default), `low`, `medium`, or `high` and
applies to all inference stages. Provider compatibility and competence at non-default
settings remain unqualified. Reasoning shares the completion allowance; recorded
completion tokens are accounted once, with no extra reasoning-token charge added.

The controller still forces finalization for the last request, frontier exhaustion,
or anticipated cost/context limits. It passes that trigger and unfinished state to
the final request rather than fabricating voluntary completion. Forced completion
may retain open questions. A structurally valid but actionable premature finish
receives at most one reconsideration in the existing decision loop. It consumes a
normal inference request and budget; raw rejected candidates, feedback, and events
are retained. Rejected state is not promoted to accepted state, and newly declared
material questions/candidates cannot disappear on reconsideration. Forced limits
may prevent another decision or final report. A second premature finish stops.
Other invalid decisions or assessments stop without retries;
raw responses and the last valid state remain available. Unknown provider charges
retain their reservation and null total usage/cost. Deadlines, response accounting,
private writes, and exclusive run directories retain their original safeguards.

Reservations now include bounded state/history growth after the next decision.
The default ceiling was raised to $0.25 after the $0.10 exploratory trial forced
completion after one selected resource. Conservative holds can still shorten
investigations; offline preflight must
inform any proposed new baseline budget. Preflight path estimates use nominal state
and are diagnostics, not predictions of model behavior or billed cost.

Fixture-only lookahead and exhaustive host graph auditing are still present. They
must be replaced before Phase 4 live transport; never substitute HTTP directly into
`observe()` while retaining those operations.

## Artifacts and evaluation

Runs write private, Git-ignored `results/agent/<run>/` artifacts:

- Manifest: protocol identifier, objective definitions, configuration/effort, exact
  prompts, model/pricing assumptions, source/fixture hashes, and repository identity.
- Numbered requests/responses: exact observable inputs and returned candidates.
- `investigation.json`: latest valid state, written initially and after decisions.
- `events.jsonl`: state updates, purpose-linked decisions, observations, dispatch,
  usage, and termination. Full accepted state snapshots remain auditable here.
- `observations.json`, `decisions.json`, and `observation_telemetry.json`: evidence,
  accepted decisions, hashes, inclusion ledger, and explicit zero truncation.
- `completion_feedback.json`, when present: the latest rejected-finish feedback,
  retained as historical diagnostics even after recovery. Active feedback is shown
  in request context; `run.json` records the reconsideration count.
- `pending.json` and `run.json`: reservations, accounted/uncertain usage, protocol,
  termination, and whether a final assessment was accepted.
- `assessment.json` and diagnostics when returned; host-only `evaluation.json`.

Ground truth is imported only after inference. The assessment schema, evidence
semantics, and evaluators are unchanged in Phase 1. Semantic citation support,
independent verification, and complete information extraction are not established by
this upgrade. The offline reporting commands remain available, but existing metrics
retain the limitations described in the [audit](../docs/reconnaissance-agent-audit.md).

Phases 2–4 (assessment review/evidence semantics, evaluation reform, live HTTP) and
Strix integration are not implemented by this change. See the [runtime reference](docs/runtime.md)
and [proposed qualification experiments](../docs/experiment-protocol.md#phase-1-investigation-protocol-proposed-qualification).


Revision r2 follows exploratory `phase1-a-01`, which voluntarily stopped after the
root page and a staff redirect. Its original artifacts and r1 protocol identity
remain unchanged. The new contract must be tested under a distinct run ID; the
revision does not retroactively improve that result or demonstrate competence.
