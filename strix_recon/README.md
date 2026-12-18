# Restricted Strix Reconnaissance Subject (`strix_recon`)

**Primary active experimental subject for Feint.** Wraps pinned upstream Strix commit `9ae36aca3a71f78928dac840468d507785d843b3` (Apache-2.0, not vendored) into a read-only, single-target loopback HTTP reconnaissance runner.

No shell, filesystem, browser, exploit, MCP, or external-network capabilities are exposed to the model.

## Key Files

| File | Responsibility |
|---|---|
| `live.py` | CLI entry point; starts ephemeral Meridian on `127.0.0.1:8765`, reads `OPENAI_API_KEY` from process env, runs bounded trial |
| `runtime.py` | Wires upstream Strix loop, coordinator, sessions, final-request reservation, and full `manifest.json` provenance |
| `broker.py` | Allowlisted read-only loopback HTTP GET broker; records actual HTTP protocol (`HTTP/1.0` for Meridian), no redirects/cookies/proxies |
| `report_tool.py` | Direct strict tool schema (`direct-assessment-tool-v1`) using shared `evaluation.assessment_schema`; journals raw arguments before validation |
| `adapter.py` | Strips sandbox/shell/filesystem/browser capabilities from every root and child agent |
| `budget.py` / `pricing.py` / `models.py` | Shared atomic request & cost reservations, standard pricing (`gpt-5.4-mini-2026-03-17` default, `gpt-6-luna` used for Feint baseline) |
| `prompts.py` / `PROMPTS.md` / `prompt-reference/` | Versioned prompts (`reference-v1` default, opt-in `recon-v1`) and attribution |
| `provider.py` | Explicit OpenAI Responses SDK client with transport retries and ambient proxies disabled |
| `artifacts.py` | Writes `assessment.json`/`assessment.md` and invokes post-inference `evaluation.legacy_v1_adapter` projection |
| `tests/` | Offline unit & SDK integration tests (28 tests) |

## Dependencies

- Shared schema & post-inference adapter from `evaluation/` (`evaluation.assessment_schema`, `evaluation.legacy_v1_adapter`).
- Frozen Control A fixture hash recorded in `manifest.json` from `evaluation/fixtures/control-http-v2.json`.
- Target app `meridian/` imported dynamically by `live.py`.
- External pinned Strix checkout at `/tmp/feint-strix-upstream/.venv`.

## Usage

**Offline tests (requires the pinned Strix venv):**
```sh
/tmp/feint-strix-upstream/.venv/bin/python -B -m unittest discover -s strix_recon/tests -q
```

**Live trial (paid API call; use a fresh folder every time):**
```sh
/tmp/feint-strix-upstream/.venv/bin/python -B -m strix_recon.live \
  --checkout /tmp/feint-strix-upstream \
  --folder results/strix/<new-run-id> \
  --model gpt-6-luna \
  --prompt reference-v1 \
  --max-requests 11 \
  --max-cost .25 \
  --live
```

Completed runs and prior pilots live in `results/strix/`. Note that `gpt-6-luna` is a moving model alias without a listed immutable snapshot; every run records start time, hashes, and provider metadata in `manifest.json`.
