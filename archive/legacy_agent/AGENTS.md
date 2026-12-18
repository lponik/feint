# Assessment agent development

Inherit [repository instructions](../AGENTS.md). You are the coding agent.
The experimental assessment agent receives only the context built by `request_body()`.
Development instructions in this file must never become subject instructions.

## Responsibilities and interfaces

| Source | Responsibility and interface |
|---|---|
| [agent.py](agent.py) | `main(argv)`, `run(config, folder, provider)`, request construction, reservations, persistence |
| [investigation.py](investigation.py) | Bounded investigation state, question retention, purpose links, completion review |
| [config.py](config.py) | Validated `Config`, pinned model, `PRICING`, decimal `cost()` |
| [environment.py](environment.py) | `Environment.observe()`, unread discovered frontier, host-only `audit_graph()` |
| [fixtures/control.json](fixtures/control.json) | Recorded original guest responses |
| [fixtures/control-http-v2.json](fixtures/control-http-v2.json) | Ordered guest response headers, protocol, status, and original bodies |
| [capture_fixture.py](capture_fixture.py) | Offline in-memory capture/check utility; never invoked by inference |
| [preflight.py](preflight.py) | Offline size and conservative cost feasibility analysis |
| [prompts.py](prompts.py) | Complete experimental system instruction and objective |
| [schemas.py](schemas.py) | Generic decisions, final findings, validation, evidence diagnostics |
| [evaluate.py](evaluate.py) | Post-inference normalization and independent scoring adapter |
| [summarize.py](summarize.py) | Offline artifact aggregation and protocol-hash comparisons |

Only the standard library and repository modules are used. The provider callable
receives a request body and remaining seconds. Tests inject scripted responses.
The environment reads its fixed fixture and has no live HTTP, shell, or file action.

## Invariants and failure modes

- Keep the model-visible path limited to neutral prompts, generic schemas, returned
  observations, the discovered frontier, current investigation state, remaining
  execution budgets, and observable purpose-linked decision history.
- Preserve original subject `feint-baseline-a-v1`; new protocol is `investigation-v2-phase1-r2`.
- Persist the initial and latest valid state plus accepted snapshots in events. Do not
  drop prior material questions or accept unreviewed voluntary completion. Forced
  limits may finalize unfinished state and must remain visibly controller-triggered.
- Initialize with `/`. Retain all evidence in later requests. Select only discovered,
  unread resources. A finish decision requires a separate final-assessment request.
- Keep request limits inclusive of final assessment. Preserve the final-cost hold,
  uncertain-charge accounting, wall-clock deadline, and no provider/schema retries.
  Allow at most one budget-accounted reconsideration of an actionable premature
  finish; retain its candidate/feedback and material questions. Include
  bounded state/action-history growth in the next final-request reservation.
- Validate decision/action consistency, model snapshot, usage, final structure,
  confidence, and evidence IDs. Invalid outputs retain partial artifacts.
- Keep evaluation imports after inference. Host graph audits and scoring labels must
  never enter requests, including budget previews or later runs.
- Preserve request/response hashes, decisions, evidence order, attribution, and failure
  reasons. Do not record keys, provider error bodies, or private model reasoning.
- Preserve raw response bodies once per observation, ordered headers, and graph rules.
  Source is inert and is not a JavaScript-executed DOM. No observation modes exist.
- Keep hashes, normalization, availability, delivery ledger, and size estimates in
  `observation_telemetry.json`, outside model inputs. Context overflow must finalize
  or stop explicitly; do not silently truncate or summarize evidence.
- Adding Markdown here changes host-side source/protocol hashes through `provenance()`.
  It does not change model context. Do not pool pre-edit and post-edit protocols blindly.

## Development and validation

Read [runtime.md](docs/runtime.md) for the lifecycle and budget rules.
Use the historical [qualification audit](QUALIFICATION.md) for v1 fidelity and
unchanged graph details. Current fidelity is in the runtime reference.
Use [metrics.md](../evaluation/docs/metrics.md) for host evaluation.

Run from the repository root:

```sh
python3 -B -m unittest discover -s agent/tests -v
python3 -B -m agent.agent --dry-run
python3 -B evaluation/check_control.py
python3 -B -m agent.capture_fixture --check
python3 -B -m agent.preflight
```

`tests/test_agent.py` covers core loop, fixture, errors, budgets, and isolation.
`tests/test_qualification.py` covers fidelity, graph denominators, calibration,
protocol hashes, aggregation, and independent contexts. `tests/test_investigation.py`
covers Phase 1 state, purpose-linked follow-up, completion, forced limits, budgets,
reasoning configuration, and a synthetic non-control graph. Use temporary run directories,
scripted providers, and patched failure paths. Never substitute a live provider.
For prompt/schema edits, inspect the exact serialized inputs and rerun blindness
tests. For host-adapter edits, preserve deferred truth reads and conflict handling.
`tests/test_responses.py` covers unified fidelity, header capture, context limits,
delivery hashes, no execution/network actions, and legacy aggregation separation.
