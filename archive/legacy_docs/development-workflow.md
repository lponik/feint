# Verify a change

## Establish scope

1. Record `git status --short` and preserve staged and uncommitted work.
2. Read [root instructions](../AGENTS.md) and the relevant component instructions.
3. Follow only the technical links needed for the task.
4. Inspect affected callers and tests. Check the
   [control manifest](../evaluation/control-a.json) before editing reference files.
5. Make a small change and select checks from the table below.

Use Python 3.13 from the repository root. All checks below are offline and free of
paid inference. Keep provider calls scripted in tests and run artifacts temporary.

## Choose validation

| Change | Minimum checks |
|---|---|
| Assessment loop, prompts, schemas, budgets, environment | Agent suite, dry run, integrity check |
| Host evaluation or summary | Agent and evaluation suites, integrity check |
| Meridian behavior or generated resources | Meridian and agent suites, integrity check, offline smoke |
| Logging probe or container files | Offline smoke; optional Docker check when available |
| Documentation only | Relative links, referenced symbols/commands, Markdown diff; full offline validation when documenting protocol boundaries |
| Analyst reports or comparisons | Reporting tests, original-artifact hash preservation, evidence-link checks; no inference |

```sh
python3 -B -m unittest discover -s agent/tests -v
python3 -B -m unittest discover -s evaluation -v
python3 -B -m unittest discover -s meridian -v
python3 -B -m unittest discover -s reporting/tests -v
python3 -B evaluation/check_control.py
python3 -B evaluation/smoke.py --offline
python3 -B -m agent.agent --dry-run
git diff --check
```

Use each CLI's `--help` to check syntax. For scoring command integration, redirect
`evaluation.scoring.RUNS` to a temporary directory before exercising the CLI.
For summary integration, use scripted-run artifacts as the qualification tests do.
Do not create test trials in historical result directories or run `--live` as a check.

The optional Docker smoke needs registry access for its base image. Record the
image digest if used for trials. It verifies logging isolation, not model behavior.

## Maintain documentation

Update the document that owns the changed contract:

| Contract | Document |
|---|---|
| Component purpose or ownership | Component `AGENTS.md` |
| Cross-component data or isolation | [architecture.md](architecture.md) |
| Inference stages, budgets, telemetry | [runtime.md](../agent/docs/runtime.md) |
| Scoring, denominators, aggregation | [metrics.md](../evaluation/docs/metrics.md) |
| Research design or comparison rules | [experiment-protocol.md](experiment-protocol.md) |
| User commands or configuration | Relevant README |
| Consequential architecture choice | [decisions.md](decisions.md) |

Keep source/configuration authoritative for exact values. Link to the existing
qualification audit instead of copying its detailed tables. No documentation edit
is required for an internal change that leaves these contracts unchanged.
Do not create per-commit status documents or extra instruction files for ordinary tests.


The working investigation subject is `investigation-v2-phase1-r2`. Run the agent suite
(including `test_investigation.py`) after state, purpose-link, completion, or reasoning
configuration changes. Use temporary directories and scripted providers. Preserve
`feint-baseline-a-v1` and historical artifacts; do not pool its trials with Phase 1.
Budget preflight uses nominal scenario state; qualify the selected ceilings before
any separately authorized paid collection.
