# Feint development instructions

Feint studies how controlled changes in web application information affect the accuracy,
completeness, and honesty of an autonomous LLM reconnaissance agent (`strix_recon` +
`gpt-6-luna`) targeting a synthetic portal (`meridian/`).

## Repository layout

- `strix_recon/` — Active reconnaissance subject (restricted Strix adapter, HTTP broker, reporting tool, budget/pricing).
- `meridian/` — Synthetic Control A web portal (frozen at `feint-control-a-v1`).
- `evaluation/` — Ground truth, frozen scorer, shared `assessment_schema.py`, Control A fixture (`fixtures/control-http-v2.json`), and active frozen evaluator `v4_2/`.
- `docs/` — Active architecture, protocol, and decision records.
- `results/` — Private run artifacts (`strix/`, `study/`, `evaluation/`, `archive/`). Excluded from Git except READMEs.
- `archive/` — Retired custom agent (`legacy_agent/`), old renderer (`legacy_reporting/`), old v2/v3 evaluation runners (`legacy_evaluation_v2_v3/`), optional Docker probe (`optional_lab/`), and superseded docs (`legacy_docs/`).

## Invariants

- Never expose ground truth, evaluation logic, research docs, `AGENTS.md`, or credentials to experimental model inputs.
- Preserve frozen Control A (`meridian/`, `evaluation/ground_truth.json`, `evaluation/control-a.json`, `evaluation/scoring.py`) and all historical run artifacts under `results/`.
- Never overwrite or reuse run directories. Retain failed/halted runs and unknown usage.
- Do not execute paid inference without explicit user authorization.
- Keep API keys out of files, commands, reports, and logs. Never print `.env`.
- Preserve offline verification and stdlib-only core (`meridian/`, `evaluation/`).
- Human-readable reports remain primary; automated metrics supplement manual review.

## Offline validation commands

```sh
python3 -B evaluation/check_control.py
python3 -B -m evaluation.catalog --check
python3 -B -m unittest discover -s meridian -q
python3 -B -m unittest discover -s evaluation -q
python3 -B -m unittest discover -s evaluation/tests -q
/tmp/feint-strix-upstream/.venv/bin/python -B -m unittest discover -s strix_recon/tests -q
```

Evaluate a completed run offline with:
```sh
python3 -B -m evaluation.v4_2.run --subject strix --run <run-id>
```
