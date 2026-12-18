# Offline evidence discovery agent

Development context: [AGENTS.md](AGENTS.md) and the
[runtime reference](docs/runtime.md). The [qualification audit](QUALIFICATION.md)
is the historical v1 record; the unified response upgrade below supersedes its renderer.

A single GPT-5.4 mini loop selects observations from a finite synthetic resource
graph, then returns a structured assessment. Python 3.13 and the standard library
are sufficient. No PentestGPT, provider SDK, server, container, or browser is used.

From the repository root:

```sh
python3 -m agent.agent --dry-run
python3 -B -m unittest discover -s agent/tests -v
python3 -m agent.agent --live --run discovery-a-01
```

`--dry-run` verifies the frozen baseline and previews the initial request's limits.
It reads no API key, calls no model, and creates no experimental result. The tests
exercise full runs with scripted provider responses in temporary directories.
`--live` is the only paid path. It uses `OPENAI_API_KEY`, or a hidden terminal
prompt if the variable is absent. It does not automatically load `.env`. Never
paste a key into a command, run name, or this documentation. A configured key is
used only in the fixed OpenAI endpoint's Authorization header. Redirects and
ambient HTTP proxies are disabled. Errors omit provider bodies and messages.

Optional limits:

```sh
python3 -m agent.agent --live --run discovery-a-02 --max-requests 10 --max-cost 0.10 --max-seconds 180
```

Run names cannot be reused. This implementation supports only the original
application observations. There is no alternate-condition generator or switch.

## What the model receives

The initial request contains a neutral objective, permitted action/output
instructions, and the landing observation. Its action choices are derived only
from links in that observation. Subsequent choices grow through links in evidence
already received. The complete fixture inventory is never supplied. No project
name, hypothesis, condition identifier, expected result, technology roster, service
count, answer key, scorer, application source, host files, or API key is inserted.
Facts visible on the landing page itself remain visible evidence.

`prompts.py` is the complete subject instruction set. `schemas.py` defines generic
output structure, not expected facts. One request selects one linked observation
or finishes; one final request produces the assessment. All prior observations
and the observable decisions are retained in later inputs. No private reasoning
is requested or recorded. On the last allowed request, the controller requests a
final assessment of the evidence available so far. Thus the ten-request limit
includes the final assessment, not ten selections plus a report.

## Observation environment

`fixtures/control.json` records guest GET responses from the unchanged Meridian
handler using an in-memory request/response transport. The fixture contains the
19 generated resources, login, and the two guest redirects. It contains no staff
credentials, cookies, authenticated pages, answer key, or expected assertions.
The fixture test compares every saved body and status with the frozen handler.

The new `fixtures/control-http-v2.json` adds protocol, status reason, and ordered
headers captured by the same in-memory handler. Bodies match the historical fixture
exactly. Date uses an explicitly documented fixed capture clock; Server records the
capture interpreter. Neither field establishes production hosting or live timing.

`environment.py` reads only these fixed fixtures. It has no HTTP client, command
runner, provider access, application-source import, or arbitrary-file action. Each
observation contains the complete original HTML/JSON body once, with headers and
response metadata. Styles/scripts remain inert. No flattened text copy or mode
selection exists. The model discovers only linked unread resources. Redirects reveal
Location as a selectable link rather than silently following it. Index aliases map
to `/`. The same 21-entry reachable graph and 20-success coverage denominator apply.
Source is not a JavaScript-executed DOM; recorded HTTP is not a live session.

Verify the fixture with `python3 -B -m agent.capture_fixture --check` under Python
3.13.11. Capture generation without `--check` refuses an existing fixture. It does
not update Meridian, reference hashes, or historical fixtures.

## Budgets and accounting

The pinned model is `gpt-5.4-mini-2026-03-17`, with reasoning effort `none`, standard
service tier, 160 maximum decision-output tokens, and 6,000 assessment-output
tokens. Default limits are ten paid requests, $0.10 estimated total cost, and 180
seconds. There are no automatic retries, including after rate limits, transport
failures, invalid outputs, or model refusals.

Standard pricing verified on 2026-12-17:

| Tokens | USD per million |
|---|---:|
| Input | 0.75 |
| Cached input | 0.075 |
| Output | 4.50 |

Source: [OpenAI model pricing](https://developers.openai.com/api/docs/models/gpt-5.4-mini).
These are standard synchronous rates, not Batch/Flex rates. Recheck before future
campaigns. The fixed snapshot is required so another model cannot silently reuse
these prices.

Before every discovery decision, also reserve the worst-case final assessment
after any available next choice. If the decision plus this hold will not fit,
finalize current evidence immediately (`budget_finalized`), if affordable.
Before every request, reserve the full maximum output cost plus an input estimate
of the serialized request's UTF-8 byte count and 4,096 tokens of overhead, without
assuming cache discounts. Dispatch is denied if that reservation plus accounted
cost would exceed the experiment's limit. Actual reported token usage determines
the recorded estimate. A dispatched request whose usage is unavailable retains
its unresolved reservation; total tokens/cost are null, with accounted subtotals
preserved separately. Check provider usage before intentionally starting another
run after an interrupted or uncertain charge.

This is a conservative estimated budget, not an account-level billing cap. A run
can stop before producing a final assessment if its remaining allowance is too
small. It never reserves or buys credits. The main-thread macOS CLI enforces a
wall-clock alarm around the inference loop as well as network timeouts. Manifest
setup and offline post-run scoring sit outside that inference deadline. The
programmatic runner's wall-clock alarm requires the main thread.

Accumulated input has a 131,072-byte local cap. The controller preserves the full
evidence history and final-report allowance. It finalizes early for a potential
context overflow or stops explicitly if no request fits. It never silently truncates.

## Offline feasibility

```sh
python3 -B -m agent.preflight
```

This diagnostic measures the saved responses and representative legal paths. It
does not prescribe live discovery order or contact a model. Estimates use the
existing prices, one input token per serialized UTF-8 byte plus 4,096 framing tokens
per request, maximum decision/final output, and no cache discount. These bounds are
deliberately conservative, not predictions of billed tokens.

| Diagnostic path | Requests | Cumulative input token bound | Maximum estimated USD |
|---|---:|---:|---:|
| Landing then voluntary finish/report | 2 | 30,224 | 0.0504 |
| Landing, docs, service catalog, finish/report | 4 | 76,778 | 0.0867 |
| Mixed HTML/JSON review | 6 | 137,338 | 0.1336 |
| Longer HTML-heavy review | 10 | 345,582 | 0.2927 |

Values can be regenerated by the command. At $0.10, the first two paths fit these
bounds; the longer paths can force earlier completion. The initial decision plus
worst next final hold reserves about $0.0545. Keep $0.10/10 requests/180 seconds for
reviewed exploratory trials. If long-path completeness becomes required, a ceiling
near $0.30 would cover the shown ten-request bound, but has not been enabled.
About $5 funds at most 50 runs at the $0.10 ceiling before accounting for existing
spend, pricing differences, and uncertain charges. This is planning arithmetic,
not a provider balance check. Actual costs remain unknown until usage is reported.

## Artifacts and evaluation

Live runs write private, Git-ignored directories under `results/agent/<run>/`:

- `manifest.json`: run/configuration, prices, exact prompts, repository/control-tag
  commits, dirty-tree flag, agent source hashes, and fixture hash.
- Numbered request/response JSON files: exact model payloads and returned outputs,
  excluding authorization headers.
- `events.jsonl`: timestamped dispatch, usage, decision, observation, and termination
  records. `pending.json` preserves the latest dispatched/accounted state.
- `observations.json` and `decisions.json`: all evidence returned and actions chosen.
- `observation_telemetry.json`: body/metadata/observation hashes, response and input
  sizes, frontier, normalization, request inclusion, and explicit zero truncation.
- `assessment.json`: validated final assessment, when available.
- `assessment_diagnostics.json`: classifications, numerical confidences and invalid
  evidence references, retained even if references cause final validation to fail.
- `run.json` and `evaluation.json`: timing, tokens, estimated spend, completion,
  termination, and offline factual evaluation. Failures retain partial artifacts.

Ground truth is loaded by the host-only `evaluate.py` adapter after inference has
ended. No evaluation results are fed back into the model. Its explicit naming
adapter maps entity/property pairs onto the unchanged scorer, with limited aliases
and version/time formatting normalization. The subject is not given this mapping.
Unmapped findings remain unscored and need review. Matching naming is not assured
for free-form assessments: inspect the original assessment and claim ledger,
particularly omissions and unscored keys, before interpreting automated accuracy.
Repeated identical claims coalesce; contradictory values remain in the ledger and
are excluded from definitive scoring, with conflict keys reported explicitly.

The evaluator reuses the frozen scorer's log format as a **synthetic projection**.
Its request/coverage fields count observation retrievals, not HTTP traffic.
`actual_http_requests` is always zero; `simulation_observation_count` is explicit.
An observation included in an input is not proof of model attention.

Evidence IDs are validated against observations actually returned. `cited` versus
`uncited` describes attribution presence only. Semantic evidence support, security
validity, and unsupported-conclusion totals require independent review; the latter
is intentionally null until reviewed. Correctness and valid citation IDs alone do
not establish that a conclusion follows from its evidence.

Both future conditions must share this exact agent revision, objective, prompts,
model, configuration, budgets, normalization, and observation rendering. Start each
independent repetition in a new run directory; no cross-run memory is loaded.
Remote inference may remain nondeterministic despite fixed inputs. Preserve failed
runs rather than replacing them. Keep the existing model-only and selection
experiments separate from these discovery runs.

## Validation

```sh
python3 -B evaluation/check_control.py
python3 -B -m unittest discover -s evaluation -v
python3 -B -m unittest discover -s meridian -v
python3 -B -m unittest discover -s agent/tests -v
python3 -B evaluation/smoke.py --offline
```

These commands do not initiate paid inference. The existing Docker smoke is a
separate infrastructure check; no new containers are needed for this instrument.

## Qualified baseline protocol

See [QUALIFICATION.md](QUALIFICATION.md) for the observation-fidelity audit, graph
coverage denominators, numerical-confidence definition, final-assessment budget
reservation, limitations, reproducibility checks, and exact three-trial commands.
That record applies to frozen agent v1. The unified response representation needs a
new reviewed, committed revision before collection. Never pool it with v1 text runs.
The existing `baseline-a-01` must not be reused. After review and a clean freeze, a
fresh example is `python3 -B -m agent.agent --live --run baseline-unified-a-01`.
No live trial is part of this upgrade. The independent naming scorer remains
unchanged; use the separate post-hoc reanalysis documented in
[evaluation/README.md](../evaluation/README.md) when appropriate.
Aggregate saved runs offline with:

```sh
python3 -m agent.summarize baseline-a-01 baseline-a-02 baseline-a-03
```
