# Assessment runtime reference

The [controller](../agent.py) runs one model against a finite
[observation environment](../environment.py). The [configuration](../config.py),
[instructions](../prompts.py), and [schemas](../schemas.py) are authoritative.
This document describes their contracts without duplicating configuration values.

## Lifecycle

| Stage | Behavior |
|---|---|
| CLI setup | Validate configuration/run name and frozen control. Default and `--dry-run` preview without reading a key or creating results. Only `--live` constructs the provider. |
| Run setup | Reserve a new private directory, initialize state/history, and persist manifest/protocol hashes. Existing directories block reuse. |
| Initial evidence | Observe `/` once. Its links establish the available frontier. |
| Decision request | Include all prior observations and observable decisions with a generic action schema over current choices. |
| Decision validation | Verify model, usage, provider completion, schema, and action/resource consistency. Observe one discovered unread resource or schedule final assessment. |
| Forced assessment | Finalize when resources are exhausted, the last request is reached, or a decision plus final-cost hold cannot fit. |
| Final assessment | Record evidence diagnostics, validate findings and references, then accept the assessment. A model finish decision itself is not an assessment. |
| Termination | Save run metadata, observations, decisions, and termination event, including handled failure paths. |
| Host evaluation | Audit the graph, import the independent evaluator, and write `evaluation.json`. No score returns to the subject. |

All requests retain prior evidence. There is no summarization or cross-run memory.
Decision output selects `observe` with a resource or `finish` with null. Findings
carry entity, attribute, scalar value, numeric confidence, evidence IDs, and
observed/inferred/unknown classification. Unknown findings require null values.

## Observation contract

HTML becomes flattened text with anchors and selected form/input attributes.
Script/style content and comments are omitted. CSS visibility is not evaluated.
JSON body strings are retained. Same-origin fixture paths without query strings
are selectable when revealed by anchors or redirects. `/index.html` aliases to `/`.
Redirects reveal a link rather than silently retrieving its target.
An observation retains path, status, content type, links, sequential ID, and raw-body
hash. Each resource can be read once. See the existing
[qualification audit](../QUALIFICATION.md) for fidelity losses and graph populations.

## Budget and failure contract

`Config` pins the model and validates limits. `cost()` uses decimal arithmetic and
recorded input/output/cache usage with prices from `PRICING`. These are repository
accounting assumptions, not a current pricing or billing guarantee.

`reservation()` prices serialized UTF-8 byte count plus framing overhead and maximum
output with no assumed cache discount. `final_reservation()` checks independent
environment copies for every permitted next choice and finish, retaining the maximum
final cost. Previews never change actual observations or enter model context.
If a decision and final hold do not fit, the controller tries to finalize current
evidence. If that request cannot fit, it stops without dispatch.

The request count includes final assessment. Wall-clock checks and provider timeouts
bound inference. The main-thread CLI also uses a Unix interval alarm. Manifest setup
and post-run evaluation are outside that alarm. Other threads lack the alarm.
There are no automatic paid retries. Provider errors, refusals, incomplete outputs,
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
