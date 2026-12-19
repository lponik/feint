# `strix_recon` (Shared Runtime Primitives)

V1 reconnaissance runtime files have been removed. This package retains only the shared transport, budgeting, pricing, provider, and artifact-writing primitives imported by `strix_recon_v2/`, `experiments/run_app_scan.py`, and `meridian/test_c6.py`:

| Module | Role |
|---|---|
| `broker.py` | Loopback-only, explicit-route HTTP broker |
| `provider.py` | OpenAI Responses API client wrapper |
| `budget.py` | Request, wall-clock, and spend limits |
| `models.py` / `pricing.py` | Token/cost reservation and settlement |
| `artifacts.py` | Writes `assessment.json` / `assessment.md` and invokes post-inference projection |
| `tests/` | Unit tests for `budget.py`, `pricing.py`, and `broker.py` |
