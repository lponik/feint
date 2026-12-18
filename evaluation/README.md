# Evaluation & Independent Ground Truth

Host-only evaluation layer. **Never imported by experimental agents or exposed to subject models.** All code uses the Python standard library only.

## Important Files

| Path | Role |
|---|---|
| `ground_truth.json` | Frozen independent Control A answer key (40 core facts + unknowns) — **do not edit** |
| `control-a.json` / `check_control.py` | Frozen Control A hash manifest and read-only integrity checker |
| `scoring.py` / `test_scoring.py` | Frozen scorer and unit tests |
| `assessment_schema.py` | Shared 8-section `ASSESSMENT` schema and validator (relocated from retired `agent/schemas.py`) |
| `legacy_v1_adapter.py` | Host-side v1 projection adapter used by `strix_recon/artifacts.py` (relocated from retired `agent/evaluate.py`) |
| `fixtures/control-http-v2.json` | Recorded Control A guest HTTP responses (relocated from retired `agent/fixtures/`; unchanged SHA-256) |
| `catalog.py` / `reference-v3.json` | Frozen v3 extended reference (121 facts) |
| `v4/` | Shared v4 reference (`extended-reference-v4`, 124 facts) and blinded adjudication workflow |
| `v4_1/` | Preserved v4.1 evaluator (span-tracked residuals, generalized patterns, separated coverage) |
| **`v4_2/`** | **Active frozen evaluator** (`independent-evaluation-v4.2`, hash `cbdaf3ab1d20405c`) — adds URL-entity & CSP phrasing normalization |
| `tests/` | Offline qualification & regression tests for `v4`, `v4.1`, and `v4.2` |

Legacy v2/v3 CLI runners and tests (`evaluate_run.py`, `reassess.py`, etc.) were moved to `../archive/legacy_evaluation_v2_v3/`.

## Common Commands

```sh
python3 -B evaluation/check_control.py
python3 -B -m evaluation.catalog --check
python3 -B -m unittest discover -s evaluation -q
python3 -B -m unittest discover -s evaluation/tests -q
python3 -B -m evaluation.v4_2.run --subject strix --run <run-id>
```

Each `v4_2.run` writes `automated.json`, `summary.md`, and a condition-label-blinded `adjudication_packet.{json,md}` under `results/evaluation/independent-evaluation-v4.2/<policy_hash>/<run-id>/`. Existing run artifacts are never modified.

## Interpretation Note

`v4.2` reliably tracks discovery, condition-neutral exposure, provenance, and structured assertions — **but under-counts accurate free-form paraphrases** (see `results/study/luna-base-a-v1/reference-assessment-comparison.md`). Always pair automated metrics with human reading of the submitted reports.
