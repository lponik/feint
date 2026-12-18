# Repository cleanup record

Cleanup performed on 2026-12-17 before formal baseline collection. No paid API
calls, commits, pushes, history rewrites, or tag changes were performed.

## Starting state and scope

The initial Git status was:

```text
?? .gitignore
?? agent/
?? results/agent/
```

Those uncommitted files were preserved. The root ignore file was extended in place.
The untracked agent was being edited concurrently during this audit; its code,
tests, prompts, fixture, and documentation were left to that work. Consequently,
agent changes in the working tree must not be attributed to this cleanup.

## Removed and consolidated files

| Files | Reason |
|---|---|
| `evaluation/pilot.py`, `evaluation/selection.py` | Superseded fixed-record and closed-catalog experiments; no current agent or logging callers |
| `evaluation/test_pilot.py`, `evaluation/test_selection.py` | Seven tests exclusively exercising the retired runners |
| `evaluation/.gitignore`, `meridian/.gitignore` | Cache and generated-output rules consolidated in root `.gitignore` |
| `results/baseline/.gitignore`, `results/model-control/.gitignore`, `results/selection/.gitignore` | Private artifact rules consolidated in root `.gitignore`; result contents preserved |

The only cross-runner dependency was selection importing pilot's payload and
evaluation helpers. No active caller needed either helper, so extraction into a
new shared module was unnecessary. The authoritative frozen scorer remains intact.
Historical protocol details moved from installation instructions into
`results/README.md`; original runners remain accessible through the frozen tag.

No PentestGPT implementation, adapter, provider package, or dependency manifest was
present. Retired runners contained their own HTTP, usage, pricing, and telemetry
code; those duplicate paths were removed with the runners. Remaining Python
imports use the standard library or repository modules. No external dependencies
were removed or introduced.

The root README now documents the current architecture, configuration, commands,
methodology, limitations, and research status. Evaluation documentation no longer
advertises retired paid workflows. Meridian documentation points to the separate
agent. The logging guide no longer references the abandoned integration.
The macOS launcher resolves its own directory instead of a developer-specific
checkout path.

## Structure and source counts

Before: `meridian/`, untracked `agent/`, `evaluation/` containing three experiment
paths (HTTP scoring, model-only, selector), private `results/`, and optional `lab/`
with root `compose.yaml`; no root README.

After: the same four primary components and optional logging infrastructure,
with only independent scoring/integrity/logging utilities in `evaluation/`, one
current agent, a root README, and historical artifact documentation in `results/`.

At the pre-edit inventory, Python source including tests totaled **20 files and
1,983 lines**. At final audit it totaled **18 files and 1,894 lines**. Counts exclude
Git metadata and bytecode caches. The cleanup itself removes exactly **373 Python
lines in four files**. Concurrent agent additions and edits account for the
difference between that removal and the observed net reduction of 89 lines;
the before/after totals are working-tree observations, not an isolated agent diff.

## Verification

Before cleanup: evaluation 11/11 and Meridian 4/4 passed; agent 16/21 passed with
five failures. Frozen integrity passed. After concurrent agent updates and this
cleanup: evaluation 4/4, Meridian 4/4, and agent 33/33 passed (41 total), including the concurrently added qualification suite.

Additional checks passed:

- Frozen control: all five reference files and 19 generated resources match;
  no reference hashes were regenerated. `feint-control-a-v1` remains unchanged.
- Agent dry run: no key read, provider call, or experimental run created.
- Offline logging: six requests, three unique resources, one redirect, one missing
  page, matching status counts and scoring.
- Scoring `start`, `stop`, and `score` exercised in a temporary directory.
- CLI help and launcher shell syntax checked; launcher path tested from an
  unrelated working directory with a stub interpreter, without starting a server.
- Python AST/import review found no retired-runner imports or third-party packages.
- Tracked files scanned for common provider keys, private key headers, and literal
  credential assignments; no findings. No secret values were printed.
- No private result data is tracked. All inventoried historical artifact hashes
  remain unchanged. Required Python, JSON, HTML, and Markdown sources are not ignored.
- Documentation references to removed runners are limited to explicit historical
  source locations in `results/README.md`. `git diff --check` passes.

Docker build/network checks and live inference were not run. Deterministic
application tests cover generated resources and in-memory handler behavior.

## Retained items and remaining work

- `evaluation/scoring.py` and its manual-trial CLI remain: the active evaluator,
  logging probe, and frozen integrity manifest depend on this exact implementation.
- `lab/`, `compose.yaml`, and `evaluation/smoke.py` remain as optional isolation and
  logging verification, independently useful despite predating the current agent.
- Historical model-only/selection result directories and partial failures remain
  private and unchanged; their scores do not establish autonomous baseline findings.
- Existing untracked `agent/.gitignore` and `results/agent/.gitignore` remain to
  preserve user work, though root rules cover the same exclusions.
- The agent, root ignore rules, and new documentation must be included in a future
  reviewed commit to be present in a fresh clone. This cleanup does not stage files.
- An unused `datetime` import was observed in concurrently edited agent tests and
  left untouched. Review that work after edits settle, then rerun verification.
- Docker's mutable base-image tag remains a reproducibility limitation; record its
  digest if the optional container is used for formal trials.
- Independent evidence-support review and formal baseline collection remain
  research work, not cleanup findings.
