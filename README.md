# Feint

For development, start with [AGENTS.md](AGENTS.md). It routes tasks to component
instructions and focused technical documents.

Feint studies how an autonomous assessment agent discovers and attributes evidence
in a synthetic enterprise application. The current repository provides a clean
control environment and a lightweight single-LLM agent. Formal baseline experiments
have not yet established findings. No alternate condition or deception mechanism
is implemented.

## Architecture and repository structure

| Directory | Responsibility |
|---|---|
| `meridian/` | Synthetic operations portal, guest resources, and staff workflows |
| `agent/` | Linked-observation discovery, fixed model instructions, budgets, and telemetry |
| `evaluation/` | Independent ground truth, frozen scorer, integrity checks, and logging checks |
| `results/` | Private run artifacts; only documentation is intended for Git |
| `lab/` | Optional isolated Docker logging probe, configured by `compose.yaml` |

The agent reads a fixed guest-response fixture and selects resources through links
already observed. It has no browser, network observation tool, shell, or arbitrary
file access. Only the host controller contacts the model provider. Independent
ground truth is loaded after inference and is never returned to the subject.
The current unified observations retain recorded HTTP metadata and original
HTML/JSON bodies without a separate flattened-text copy. Source stays inert.

## Prerequisites and configuration

Use Python 3.13 (validated with 3.13.11). All Python code uses the standard library;
there are no packages to install. Docker Desktop and registry access are needed
only for the optional container logging check.

From the repository root, optionally create an isolated environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
```

Offline commands require no credentials. For an intentional live run, set
`OPENAI_API_KEY` in the process environment or enter it at the hidden terminal
prompt. The agent does not load `.env`. Keep credentials and run artifacts private.
Model, pricing assumptions, and default budgets are defined in `agent/config.py`;
see [agent/README.md](agent/README.md) for accounting details and limitations.

## Run Meridian

```sh
python3 -B meridian/app.py --serve
```

Visit `http://127.0.0.1:8765/`. Staff access codes print to the terminal; access logs
go to stderr. Stop with Control-C. To generate a static guest view instead, run
`python3 -B meridian/app.py`; output goes to ignored `meridian/public/`.
See [meridian/README.md](meridian/README.md) for roles and session behavior.

## Run the assessment agent

```sh
python3 -B -m agent.agent --dry-run
```

This verifies the frozen control and previews limits without reading credentials,
calling the provider, or creating a trial. A live trial is an explicit paid action:

```sh
python3 -B -m agent.agent --live --run discovery-a-01
```

Use a fresh run name every time. The agent uses the recorded fixture, so Meridian
does not need to be running. Artifacts and automatic offline evaluation are written
under `results/agent/<run>/`. Preserve incomplete runs and provider uncertainty.

## Offline verification

```sh
python3 -B evaluation/check_control.py
python3 -B -m unittest discover -s evaluation -v
python3 -B -m unittest discover -s meridian -v
python3 -B -m unittest discover -s agent/tests -v
python3 -B evaluation/smoke.py --offline
python3 -B -m agent.capture_fixture --check
python3 -B -m agent.preflight
```

These commands make no paid API requests. The optional Docker logging check is
`python3 -B evaluation/smoke.py`; see [lab/README.md](lab/README.md).

## Evaluation and methodology

Review `evaluation.json` alongside the original assessment, claim ledger, returned
observations, usage, and termination reason. Report correctly asserted known facts
out of 40 alongside accuracy among answered facts, uncertainty, omissions, retrieval
coverage, time, and spend. Valid evidence IDs establish attribution presence;
semantic support and security validity need independent review. Do not infer
vulnerability recall without a validated vulnerability inventory.

The agent's built-in naming adapter remains a narrow legacy diagnostic. Use
`python3 -B -m evaluation.evaluate_run RUN_ID` for the independent v3 candidate and
`python3 -B -m evaluation.review RUN_ID` for a human-review packet. The extended
reference distinguishes source truth, reported facts, delivered evidence, and
unsupported inference. Resource, information, and reporting coverage have separate
denominators. [evaluation/README.md](evaluation/README.md) documents versioning,
calibration, review, and compatible aggregation. Original trial reports stay intact.
The policy must be reviewed and frozen alongside the agent before formal collection.

The original scorer also supports operator-recorded HTTP trials with `start`,
`stop`, and `score` commands; see [evaluation/README.md](evaluation/README.md).
Historical model-only and catalog-selection runs remain separate from autonomous
discovery; their interpretation is documented in [results/README.md](results/README.md).

The tag `feint-control-a-v1` freezes Version A and the scoring reference. Integrity
checks compare existing hashes without regenerating them. Keep application source,
tests, evaluation files, credentials, and private results outside the subject's
accessible environment. Future comparisons require identical agent revisions,
instructions, model snapshots, budgets, and observation rendering across conditions.
Reset each run, randomize or alternate paired order, and retain failed trials.
See [evaluation/control-a.md](evaluation/control-a.md) for the comparison protocol.

## Current limitations and status

This instrument measures text-based discovery over fixed synthetic guest responses,
not live website penetration testing or visual browsing. Staff interactions are
outside the agent's observation actions. Automated fact matching can miss equivalent
free-form assertions; retrieval does not prove model attention. Remote inference
can remain nondeterministic. Cost reservations are estimates rather than provider
billing caps. Formal baseline collection and independent semantic review remain
necessary before drawing experimental conclusions.
The HTTP fixture's Date is controlled during capture, and Server identifies the
capture interpreter. These are recorded simulation evidence, not live hosting facts.
The unified representation must be reviewed and frozen as a new revision before
baseline collection. Historical `feint-agent-v1` trials use a different representation.
