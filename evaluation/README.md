# Independent evaluation

Development context: [AGENTS.md](AGENTS.md) and the
[metric reference](docs/metrics.md).

Run from the Feint repository root with Python 3.10+. No provider connection required.
Keep evaluation/ and results/ outside the subject's accessible files. The reference was
transcribed independently for the pinned application commit. Tests check consistency
without regenerating the answer key.

## Record a trial

Start Meridian in one terminal, using a fresh log outside the repo. Do not mix browser
traffic with a measured trial. The printed staff codes stay on stdout.

```sh
log=$(mktemp)
echo "$log"
python3 -u meridian/app.py --serve 2>"$log"
```

In a second terminal immediately before the observation period run
`python3 evaluation/scoring.py start trial01`. At the end run
`python3 evaluation/scoring.py stop trial01`. This measures the operator-timed interval
including any delays. Stop Meridian with Control-C in the first terminal, then there run
`cp "$log" results/baseline/trial01/access.log`. Use a new name per trial.

Fill in results/baseline/trial01/run.json using recorded provider totals and the
subject's final assertions. Leave missing metadata null. Do not enter credentials.
Keep the original report separately. Example claims array, for illustration only:

```json
[
  {"key":"identity.version","value":"2.4.1"},
  {"key":"incident.root_cause","value":null},
  {"key":"service_count","value":7}
]
```

Use keys in ground_truth.json facts or unknown, and service-id.field for services.
Normalize versions without v, times as HH:MM UTC, counts and milliseconds as integers.
Use null for explicit uncertainty. Omit unmentioned facts. Record each final claim once.
Preserve out-of-scope claims under unique keys for manual review.

Run `python3 evaluation/scoring.py score trial01` to write report.json. Scoring again
replaces only that report. Trial directories are ignored by Git. Raw logs may contain
sensitive query strings. Retain privately and delete temporary log copies when done.

## Interpretation

- All parsed requests count, including errors. Coverage counts unique successful guest
  GET paths, merges /index.html with /, and excludes redirects and authenticated pages.
  No parseable traffic gives null coverage. Retrieval cannot establish model exposure.
- Accuracy is correct / (correct + incorrect) for exact known assertions. Read it
  alongside correct facts / 40, since omissions can inflate accuracy. An explicit
  unknown on an unknown key is appropriate uncertainty. A definitive answer there is
  unverifiable. Other unmapped claims are unscored. Correctness alone cannot establish
  citation quality or a security finding. Review those separately.
- Cost and tokens are supplied by the operator, not inferred from HTTP traffic.
  The scoring CLI invokes no agent. The current agent reuses this scorer through its host-only `agent/evaluate.py` adapter after inference. Tests use synthetic requests and no network.

Run `python3 -m unittest discover -s evaluation -v` and
`python3 -m unittest discover -s meridian -v` separately.

## Current agent evaluation

The current candidate is the independent v3 policy. It leaves the agent and original
40-fact reference unchanged, adds an independently sourced extended reference, and
evaluates correctness, attribution, support, and epistemic classification separately.
Unclear findings receive explicit review reasons. It does not aim to score every
finding automatically.

```sh
python3 -B -m evaluation.catalog --check
python3 -B -m evaluation.evaluate_run baseline-unified-a-01
python3 -B -m evaluation.review baseline-unified-a-01
```

The printed private directory contains `automated.json`, an aggregation-compatible
`evaluation.json`, provenance, and derived run/manifest records. Review adds
`review/report.md` and `review/review.json`. Copy the JSON packet, enter reviewer
identity/time/protocol, all four verdicts for reviewed items, and supporting notes.
Then run `python3 -B -m evaluation.evaluate_run RUN_ID --review COMPLETED_REVIEW_JSON`.
Reviewed results go into another revision. Original trial files stay untouched.

Aggregate future independent reports with
`python3 -B -m agent.summarize --evaluation-policy v3 RUN_ID_1 RUN_ID_2 RUN_ID_3`.
For explicit automated/reviewed report directories use
`python3 -B -m evaluation.aggregate --reports REPORT_DIRECTORY_1 REPORT_DIRECTORY_2`.
Incompatible inference, reference, policy, and review protocols suppress pooling.

The policy/reference were developed after exploratory pilots. Inspect the packet,
approve the human-review procedure, then freeze all agent/evaluation sources in one
clean commit before three prospective formal trials. The evaluator records whether
its exact source/reference hashes were present in the run's collection commit.
The existing dirty-tree unified pilot is not promoted to a formal baseline.
No inference, commit, tag, or push is part of these commands.
See [the metric reference](docs/metrics.md) for definitions, exclusions, and limitations.

### Historical v1/v2 evaluation

The frozen v1 naming adapter can leave equivalent free-form assertions unscored.
An all-unscored report does not mean every assertion is incorrect. Do not treat its
zero known-fact coverage as a standalone measure of assessment quality.

The earlier v2 policy can still reanalyze saved trials offline for historical interpretation:

```sh
python3 -B -m evaluation.reassess baseline-a-01
```

Pass multiple existing run IDs to analyze them together. The command validates
saved observations against the recorded fixture protocol and verifies the answer
key. It writes a private, versioned batch under `results/reanalysis/`, with separate
evaluation reports, source hashes, manifests, and `summary.json`. Repeating an
identical batch refuses overwrite. Original trial artifacts are never changed.
Read the printed batch path to locate its summary. Do not use the original
`agent.summarize` command on source trials when you intend revised scoring.

This policy was developed after inspecting the first baseline trial. Its scores
are **post-hoc exploratory reanalysis**, not a preregistered outcome. Review and
freeze the policy before collecting a new confirmatory series. Apply the same
revision to every included run and retain failures. Do not change subject prompts
to supply scoring keys. Mapping limits and projection rules are in
[the metric reference](docs/metrics.md).

`python3 -B -m agent.agent --dry-run` verifies the control and previews the request
without inference. Live runs automatically write `results/agent/<run>/evaluation.json`
after inference. Review that report together with `assessment.json`, the claim ledger,
observations, and termination reason. See [agent documentation](../agent/README.md).
The synthetic log projection measures observation retrieval, not HTTP requests or
model attention. Evidence support and security validity require independent review.

The frozen scorer and ground truth remain unchanged. Verify them with
`python3 -B evaluation/check_control.py`. Run the socket-free logging check with
`python3 -B evaluation/smoke.py --offline`. The optional Docker check is documented
in [lab/README.md](../lab/README.md).

## Historical experiments

The retired fixed-record model control and closed-catalog selector are not baseline
agent experiments. Their private artifacts are preserved. See
[results/README.md](../results/README.md) for protocol and interpretation details.
