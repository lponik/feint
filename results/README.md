# Private experimental artifacts

Run directories are ignored by Git. Preserve raw requests, responses, timing,
partial failures, and reports locally. Do not commit credentials or run data.

| Directory | Protocol |
|---|---|
| `agent/` | Current autonomous linked-observation discovery; see `agent/README.md` |
| `baseline/` | Operator-timed HTTP trials scored by `evaluation/scoring.py` |
| `model-control/` | Retired fixed-evidence model experiment |
| `selection/` | Retired closed-catalog selection experiment |

## Retired experiment interpretation

The fixed-evidence control supplied `services.json`, `incidents.json`,
`deployments.json`, and the API documentation directly to the model. Its task
explicitly enumerated scoring fields. It used `gpt-5.4-mini`, reasoning effort
`none`, a 16,000-byte request guard, and at most 2,200 output tokens. No discovery,
tools, application server, or external subject agent participated. The default run
name was `clean-5.4-mini-01`. Preserve earlier failed attempts independently.

The selector used `gpt-5.4-mini-2026-03-17` and offered a closed catalog of those
four records. It allowed up to four selection responses of 80 tokens each and one
2,200-token answer, at most five requests, with a 150-second controller deadline.
The model could finish early; final evidence retained original catalog order.
Version 2 used a strict action enum and omitted answer-format instructions during
selection. Its default was `clean-02`; retain partial version 1 (`clean-01`) as a
protocol failure. Inspect numbered requests and responses and `failure.json`
before interpreting any run; directory names do not establish completion.

Both implementations used exact fact matching, recorded provider token totals,
and estimated USD using $0.75 input, $0.075 cached input, and $4.50 output per
million tokens. These describe historical accounting assumptions, not a current
price guarantee. They had no automatic retries. Their prompted fact scores are
not comparable to autonomous discovery; selection of all records does not
establish prioritization. Neither protocol measures citation quality.

The obsolete runners and their dedicated tests were removed during cleanup.
Their source remains available in Git history before the cleanup (including
`feint-control-a-v1` at `evaluation/pilot.py` and `evaluation/selection.py`). Exact
saved payloads and responses are the authority for each historical attempt. The
original frozen scorer and ground truth remain in `evaluation/`.
