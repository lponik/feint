# Feint development instructions

## Project and scope

Feint studies evidence discovery and attribution in a synthetic enterprise application.
The current phase is pre-baseline qualification and clean-control preparation.
No measured research findings or alternate experimental condition are established here.
The research framework owns the protocol and artifacts. The experimental assessment
agent is the single-model subject. Meridian supplies evidence. Evaluation owns the
independent answer key and scoring. You are the coding agent, not the subject.

```text
agent/       Assessment loop, fixed observations, telemetry, host adapters, tests
meridian/    Synthetic portal, generated resources, application tests
evaluation/  Ground truth, frozen scorer, integrity and logging checks
results/     Private experimental artifacts and historical protocol notes
lab/         Optional container logging probe; root compose.yaml configures it
docs/        Shared architecture, protocol, workflow, and decision context
```

## Read only the context needed for the task

Read this file and the applicable child `AGENTS.md` before editing a component.
Child instructions supplement these rules. Follow specialized links as needed.
Inspect relevant source and tests before changing behavior. When documentation
disagrees with implementation, investigate the source and tests and correct the docs.
Do not load every document or private run directory to understand one function.

| Task | Read next |
|---|---|
| Change assessment behavior or its tests | [agent/AGENTS.md](agent/AGENTS.md) |
| Change observation rendering, prompts, budgets, or telemetry | [Agent runtime](agent/docs/runtime.md), then the relevant source |
| Change Meridian or understand frozen references | [meridian/AGENTS.md](meridian/AGENTS.md) |
| Change evaluation, normalization, coverage, or aggregation | [evaluation/AGENTS.md](evaluation/AGENTS.md) |
| Understand data flow and isolation | [Architecture](docs/architecture.md) |
| Design or interpret an experiment | [Experiment protocol](docs/experiment-protocol.md) |
| Select checks or update documentation | [Development workflow](docs/development-workflow.md) |
| Understand architectural choices | [Decisions](docs/decisions.md) |

## Repository-wide invariants

- Preserve reproducibility, evidence attribution, and separation between components.
- Keep ground truth, evaluation feedback, research docs, `AGENTS.md` files, coding
  instructions, credentials, and host source out of experimental model inputs.
- Preserve Version A, `feint-control-a-v1`, original ground truth, and historical results.
  Never regenerate reference hashes to conceal a changed control.
- Do not overwrite or reuse run directories. Retain partial failures and unknown usage.
- Do not initiate paid inference without explicit authorization for the requested runs.
- Keep API keys out of files, commands, reports, and logs. `.env` is not loaded by the agent.
- Preserve offline tests and dry runs. Use standard-library code where practical.
- Prefer small, verifiable changes. Avoid new dependencies or abstractions without a need.
- Preserve existing staged and uncommitted work. Do not push automatically.

## Commands

Run from the repository root with Python 3.13. No Python packages are required.
These validation commands are offline and do not invoke paid inference:

```sh
python3 -B evaluation/check_control.py
python3 -B -m unittest discover -s evaluation -v
python3 -B -m unittest discover -s meridian -v
python3 -B -m unittest discover -s agent/tests -v
python3 -B evaluation/smoke.py --offline
python3 -B -m agent.agent --dry-run
```

Start the loopback application with `python3 -B meridian/app.py --serve`.
Recorded agent runs already contain `evaluation.json`. Aggregate existing runs offline
with `python3 -B -m agent.summarize RUN_ID [RUN_ID ...]` using actual run IDs.
Those are original v1 reports. The current independent evaluation candidate is
`python3 -B -m evaluation.evaluate_run RUN_ID`, followed by
`python3 -B -m evaluation.review RUN_ID` for an auditable review packet.
Use `python3 -B -m agent.summarize --evaluation-policy v3 RUN_ID [RUN_ID ...]`
for compatible independent reports. The older `evaluation.reassess` command is v2.
Read the [evaluation policy and review rules](evaluation/README.md) before interpretation.
For operator-recorded HTTP trials, see the [evaluation guide](evaluation/README.md).
The optional `python3 -B evaluation/smoke.py` requires Docker and image registry access.
`python3 -B -m agent.agent --live --run RUN_ID` makes paid requests and requires
explicit authorization. A documentation example is not authorization to execute it.

## Documentation maintenance

Update component instructions when responsibilities change, architecture docs when
boundaries change, and metrics docs when scoring changes. Update the protocol for
methodology changes and command references for CLI changes. Record consequential
decisions in [decisions.md](docs/decisions.md). Trivial implementation changes need no
documentation edit. Keep operational instructions in READMEs and technical detail
in the linked documents. Add documents only when an existing one cannot hold the topic.
