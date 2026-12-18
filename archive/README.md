# Archive (Retired Code & Optional Legacy Tooling)

This directory holds retired source code, optional tooling, and historical documentation kept intact for provenance and recovery — **none of it is imported by active Feint workflows**.

| Directory | Contents | Why Archived |
|---|---|---|
| `legacy_agent/` | Original custom single-LLM fixture agent (including uncommitted `investigation.py` and tests) | Replaced by `strix_recon`. Shared `schemas.py`, `evaluate.py`, and `control-http-v2.json` were relocated to `evaluation/`. Also recoverable at Git tag `feint-baseline-a-v1` (`7dd5da8`). |
| `legacy_reporting/` | Offline Markdown renderer for the retired custom agent | Only consumed `results/agent/` artifacts; `strix_recon` writes its own `assessment.md`. |
| `legacy_evaluation_v2_v3/` | Old v2/v3 evaluation runners & tests (`evaluate_run.py`, `reassess.py`, `normalization.py`, `aggregate.py`, `review.py`, `test_policy.py`, `test_normalization.py`) | Imported the retired `agent/` package. Superseded by `evaluation/v4_2/`. |
| `optional_lab/` | Optional Docker logging probe (`lab/` + `compose.yaml`) | Independent container logging check; not used by `strix_recon` or Meridian offline tests. |
| `legacy_docs/` | `CLEANUP.md`, `reconnaissance-agent-audit.md`, `strix-integration.md`, `development-workflow.md` | Historical planning/audit notes from earlier phases. |

Active code lives in `strix_recon/`, `meridian/`, and `evaluation/`. Historical run data lives in `results/archive/`.
