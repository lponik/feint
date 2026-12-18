# Independent evaluation development

Inherit [repository instructions](../AGENTS.md). Evaluation owns reference truth and
host-side interpretation. Never introduce truth, scoring keys, graph inventories,
research documentation, or evaluation feedback into experimental model inputs.

## Ownership and interfaces

| Source | Responsibility |
|---|---|
| [ground_truth.json](ground_truth.json) | Independent known facts, unknowns, guest resources, provenance |
| [scoring.py](scoring.py) | Frozen `score(run, log)` and operator-trial CLI |
| [control-a.json](control-a.json) | Frozen source and generated-resource hashes |
| [check_control.py](check_control.py) | Read-only reference comparison |
| [test_scoring.py](test_scoring.py) | Ground-truth consistency, traffic, labels, invalid-input tests |
| [smoke.py](smoke.py) | Fixed logging probe and score checks, offline or Docker |
| [normalization.py](normalization.py) | Versioned post-hoc projections, provenance, and mapping diagnostics over the frozen adapter |
| [reassess.py](reassess.py) | Append-only offline reanalysis of saved trials and policy-bound aggregation |
| [reference-v3.json](reference-v3.json), [catalog.py](catalog.py) | Extended reference, authority hashes, source anchors, exposure selectors |
| [policy.py](policy.py), [measurements.py](measurements.py) | Deterministic mapping, independent verdict dimensions, counted metrics |
| [evaluate_run.py](evaluate_run.py) | Transcript validation, confirmed delivery, versioned v3 reports |
| [review.py](review.py), [aggregate.py](aggregate.py) | Condition-label-blinded review packets, decision incorporation, compatible summaries |
| [../agent/evaluate.py](../agent/evaluate.py) | Naming/value normalization, finding ledger, conflicts, citations, calibration |
| [../agent/summarize.py](../agent/summarize.py) | Offline per-run reports, compatible-protocol statistics, usage totals |

The adapter and aggregator live in `agent/` because they consume its artifact
schema. They execute on the host, after inference. Do not move them into subject
context or duplicate their logic in a second scorer. All imports use the standard
library or repository code. Read [metrics.md](docs/metrics.md) before interpreting fields.
V3 is the current independent evaluation candidate. V1/v2 remain historical policies.
The v2 normalizer wraps the frozen adapter and scorer rather than changing them.
Keep new post-hoc analysis under `evaluation/` so the frozen agent source stays intact.

## Invariants and interpretation

- Preserve original truth and scorer bytes. Both are covered by frozen hashes.
- Normalize only in the host adapter. Keep aliases explicit and tested.
- Preserve unmapped findings for review. Unscored does not mean incorrect.
- Keep unknown, abstained, unverifiable, conflicting, and incorrect labels distinct.
- Coalesce identical mapped claims but preserve findings. Exclude conflicting keys
  from definitive key-level scoring and retain their ledger rows.
- Distinguish successful observation coverage, factual accuracy, and attribution.
  Synthetic projected logs do not represent actual HTTP traffic or model attention.
- Keep numeric confidence distinct from correctness. Calibration samples exclude
  unknown, unmapped, abstained, and conflicting findings.
- Aggregate completed runs only when protocol and truth hashes match. Retain all
  failures and unknown usage in totals. Never replace unknown costs with zero.
- Citation IDs alone do not establish semantic support or security validity.
  Keep those manual-review metrics separate until independently reviewed.
- Never turn ambiguity into a correct verdict to improve mapping statistics.
  Source truth, reported configuration, delivered evidence, and inference are distinct.
- Review decisions need four explicit dimensions, rationale, reviewer/protocol identity,
  timestamp, and matching report/evidence hashes. Do not overwrite automatic reports.

## Validation and common tasks

For adapter or aggregation changes, also read [agent/AGENTS.md](../agent/AGENTS.md)
and run the agent tests. For methodology changes, read the
[experiment protocol](../docs/experiment-protocol.md) and preserve historical interpretation.

Run from the repository root:

```sh
python3 -B -m unittest discover -s evaluation -v
python3 -B -m unittest discover -s agent/tests -v
python3 -B evaluation/check_control.py
python3 -B evaluation/smoke.py --offline
python3 -B -m evaluation.catalog --check
```

Tests use synthetic claims and logs, scripted providers, and temporary artifacts.
The [evaluation README](README.md) documents operator-recorded `start/stop/score`
trials. Historical model-only and selection results remain separate from discovery.
For v3 evaluation use `python3 -B -m evaluation.evaluate_run RUN_ID` and
`python3 -B -m evaluation.review RUN_ID`. Policy freeze and formal paid trials require
separate review/authorization. Do not automatically commit, tag, push, or collect trials.
