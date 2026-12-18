# Assessment runtime reference

The working protocol is `investigation-v2-phase1-r2`; the original is retained at
`feint-baseline-a-v1`. The [controller](../agent.py) runs one model against a finite
[observation environment](../environment.py). The [configuration](../config.py),
[instructions](../prompts.py), and [schemas](../schemas.py) are authoritative.
This document describes their contracts without duplicating configuration values.

## Lifecycle

| Stage | Behavior |
|---|---|
| CLI setup | Validate configuration/run name and frozen control. Default and `--dry-run` preview without reading a key or creating results. Only `--live` constructs the provider. |
| Run setup | Reserve a new private directory, initialize state/history, and persist manifest/protocol hashes. Existing directories block reuse. |
| Initial evidence | Observe `/` once. Its links establish the available frontier. |
| Decision request | Include prior observations, current objectives/questions, purpose-linked actions, and remaining budgets with a generic action schema over unread choices. |
| Decision validation | Verify model, usage, provider completion, schema, and action/resource consistency. Validate state retention, citations, purpose links, and completion review. Observe one discovered unread resource or schedule final assessment. |
| Forced assessment | Finalize when resources are exhausted, the last request is reached, or a decision plus final-cost hold cannot fit. |
| Final assessment | Record evidence diagnostics, validate findings and references, then accept the assessment. A model finish decision itself is not an assessment. |
| Termination | Save run metadata, observations, decisions, and termination event, including handled failure paths. |
| Host evaluation | Audit the graph, import the independent evaluator, and write `evaluation.json`. No score returns to the subject. |

All requests retain prior evidence and the latest investigation state. Earlier state
snapshots remain in host events rather than being repeated in action history. There
is no summarization, interrupted-run resume, or cross-run memory. Voluntary finish
requires every objective satisfied/limited, material questions answered/deferred,
and reasoned unread-frontier dispositions; grouped paths are allowed. This is a
completion contract, not independent validation of the model’s judgment. Every
explicitly deferred question needs a best-next-resource/expected-information review.
Material follow-ups and unread redirect destinations for such questions block finish.
At most one rejected-finish reconsideration can return to the normal decision loop;
it is counted, budget-checked, and cannot discard newly raised material questions.
Other schema/provider errors retain the no-retry behavior. Completion summaries
allow 1,600 characters within the unchanged shared 12,288-byte decision bound.
Decision output selects `observe` with a resource or `finish` with null. Findings
carry entity, attribute, scalar value, numeric confidence, evidence IDs, and
observed/inferred/unknown classification. Unknown findings require null values.

## Observation contract

Every observation contains its ID, resource, protocol, status/reason, ordered header
pairs, content type, redirect location, original body in `content`, and revealed links.
HTML attributes, comments, metadata, styles, and scripts remain inert source.
JSON body strings retain original ordering. There is no additional extracted text.
Same-origin fixture paths without query strings
are selectable when revealed by anchors or redirects. `/index.html` aliases to `/`.
Redirects reveal a link rather than silently retrieving its target.
Each resource can be read once. Link discovery is independent of representation
size and preserves v1 eligibility. The historical [qualification audit](../QUALIFICATION.md)
describes the old flattened representation; its graph populations still apply.

`fixtures/control.json` remains unchanged as the historical body/status record.
`fixtures/control-http-v2.json` adds captures from the frozen in-memory handler.
`capture_fixture.py` sends predefined guest GETs without sockets. It verifies bodies
and statuses against v1 before writing a new file exclusively. `--check` compares
without writing. The capture clock fixes Date at 17 December 2026 19:00 UTC, explicitly
recorded as normalization. No real wall-clock Date is claimed. Server is captured
from Python 3.13.11 and is not evidence about production hosting. Capture verification
requires that interpreter version; ordinary runs consume the saved data unchanged.
Fresh staff codes exist only inside transient handler state. They are never emitted
into the fixture. Captured responses contain no cookies or authenticated content.

## Budget and failure contract

`Config` pins the model and validates limits. `cost()` uses decimal arithmetic and
recorded input/output/cache usage with prices from `PRICING`. These are repository
accounting assumptions, not a current pricing or billing guarantee.

`reservation()` prices serialized UTF-8 byte count plus framing overhead and maximum
output with no assumed cache discount. `final_reservation()` checks independent
environment copies for every permitted next choice and finish, retaining the maximum
final cost, plus two times the maximum serialized decision size and 512 bytes for
state/action-history growth, JSON escaping, and budget metadata changes. Previews
never change actual observations or enter model context. These operations are
fixture-only and must be redesigned before introducing live transport.
If a decision and final hold do not fit, the controller tries to finalize current
evidence. If that request cannot fit, it stops without dispatch.

The local serialized-input cap is `Config.max_context_bytes`, default 131,072 bytes.
`final_context_bytes()` checks the maximum final request after each available next
choice, with the same bounded state/history growth allowance. If that would exceed the cap, the controller finalizes current evidence with
`context_finalized`. If the current request itself cannot fit, it records
`context_limit` without dispatch. Cost guards remain independent. No information is
truncated or replaced by model summaries. All history remains in each later input.
This is a conservative local input bound, not a claim about the provider context window.

The model receives remaining requests (including final), discovery slots, estimated
cost, time, and context cap at each request. The selected reasoning effort is
configured, sent, and protocol-hashed; default remains `none`. Decision output is
2,000 tokens by default to accommodate state and explicit completion review.

The request count includes final assessment. Wall-clock checks and provider timeouts
bound inference. The main-thread CLI also uses a Unix interval alarm. Manifest setup
and post-run evaluation are outside that alarm. Other threads lack the alarm.
There are no provider retries. One finish reconsideration is allowed only while
normal request/cost/time/context guards permit it. Provider errors, refusals, incomplete outputs,
invalid schema/usage/model, timeouts, and interruption retain partial artifacts.

## Telemetry contract

Requests and `pending.json` persist before dispatch. A dispatched request without
valid usage retains an unresolved reservation. Total usage/spend stays null while
accounted subtotals remain available. Reconcile provider usage independently.
`save()` writes private temporary files, flushes them, and replaces the target.
Events append with timestamps and flush before execution continues.

The [agent README](../README.md) lists artifacts. Manifests record prompts, source,
fixture, schemas, model/configuration, commits, and hashes. Requests contain no
Authorization header. Provider redirects/proxies are disabled; sanitized errors
retain status/code rather than raw bodies. No private model reasoning is requested.
Abrupt process death can leave `pending.json` without normal finalization. Preserve
that directory and investigate charges rather than rerunning into the same name.

`observation_telemetry.json` records raw-body/metadata hashes, original wire-response
size, serialized observation size/hash, byte-based token upper bound, sequence,
frontier, normalization, truncation/omission counts, and request inclusion IDs.
Metadata hashes cover protocol/status/reason and ordered headers. Observation hashes
cover sorted-key, UTF-8 JSON with standard JSON spacing. Exact transmitted payloads
remain in numbered request files with controller request hashes. No observation
body is duplicated in this ledger. `delivered_in_requests` records inclusion at
attempted dispatch, not proof of provider receipt or model attention. Transport
failure can leave delivery uncertain. Representation labels and this ledger stay
host-only. Nothing is truncated, so truncation/omission counters remain zero.

Raw source is not a browser DOM. Recorded responses are not a live network session.
The environment cannot establish rendering, interaction, timing, TLS, real hosting,
or general performance of real penetration-testing agents.
