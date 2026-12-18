# Independent evaluation policy

The current candidate is `independent-evaluation-v3`. It runs offline after inference.
It does not change the assessment agent, its observations, or its instructions.
The original frozen [40-fact reference](../ground_truth.json) and
[scorer](../scoring.py) remain unchanged. Original run reports remain immutable.

## Reference architecture

[reference-v3.json](../reference-v3.json) contains 121 canonical properties: 118
established properties and three explicitly unestablished properties. It retains
all 40 original known facts. Properties cover identity, labels, snapshot, functionality,
service records, recorded headers/protocol/formats, guest routes/redirects, incident
updates, and source-established roles/access boundaries.

Every property has an entity, property, value, type, epistemic basis, authority file
hash/locator, and permitted observation selectors. Source-established properties
also retain source excerpts. [catalog.py](../catalog.py) builds/checks the reference
from the frozen answer key, verified response fixture, and independently inspected
Meridian source. It never reads pilot conclusions. `load()` checks authority hashes
and independently rebuilt definitions. Capture metadata describes the synthetic
interpreter and controlled clock, not verified production hosting.

A reference value can describe an application report, a recorded response, source
implementation, or something not established by the instrument. Runtime/region
reports are not proof of actual infrastructure. Source-only roles and implementation
language are factual references but do not become guest-observable evidence.
The purpose descriptor requires human semantic judgment. Unknown actual cloud,
deployment region, and incident cause are not declared false facts.

The catalog is scoped to the original application. A future condition needs a
reviewed reference with independently verified authorities. The adjudicator never
uses a condition label to decide correctness. This work implements no Version B.
Canonical propositions can overlap, such as a global runtime report and individual
service runtime reports. They are not independent statistical samples. Freeze fact
granularity before collection and retain the separate original-40 outcome.

## Deterministic normalization

[policy.py](../policy.py) resolves explicit entity/property aliases, nested service
properties, known service names/identifiers, and resource path aliases. It normalizes
case, whitespace, version prefixes, timestamp formats, millisecond/second units,
explicit Boolean strings, set values, and explicit unknowns. Timestamp normalization
retains the snapshot date context; an old date is not silently reduced to the same time.

Every finding retains its original claim/value/classification/confidence, canonical
entity/property, normalized value, candidates, mapping status, method, and explanation.
No fuzzy similarity, embedding model, paid evaluator, truth-value search, or hidden
scoring-key feedback is used. Ambiguous platform versions, free-form negation,
compound prose, implicit Boolean descriptions, and runtime scope stay reviewable.
A reference-equivalent value is not proof that every clause of a sentence is true.

Factual labels are `correct`, `incorrect`, `partially_correct`, `unknown`,
`unverifiable`, and `unmapped`. A strict nonempty subset of a complete set reference
is partially correct; adding false members is incorrect. An omitted property gets
no finding label. Canonical property resolution and successful value normalization
are separate. An explicit unknown is not automatically an error on a known but
undelivered property. Unverifiable actual infrastructure is not factually false.

## Independent evidence dimensions

| Dimension | Automatically established cases | Manual cases |
|---|---|---|
| Factual correctness | Typed reference comparison; explicit unknown/unverifiable; strict set subset | Paraphrases, ambiguous entity/scope, compound statements |
| Attribution | Missing/invalid IDs; relevant or irrelevant property selectors | Contextual relevance not captured by selectors |
| Support | Direct selector/value match; conflicting or contrary values; missing evidence | Reasonable inference, source-to-runtime implications, broad sentence entailment |
| Epistemic classification | Directly observed property; appropriate uncertainty; unsupported structured assertion | Correct inference, overstated certainty, subjective scope |

Citation validity alone never establishes support. A valid relevant citation can
support an incorrect conclusion or contradict it. A source-correct Python backend
claim can still have insufficient cited evidence. Deployment-region assertions do
not become reported-region assertions merely because the strings match.
Open-ended set evidence that lacks a member is insufficient, not automatically a
contradiction. Conflicting cited values remain explicitly unresolved.

## Coverage populations

The evaluator distinguishes the established reference inventory, observable reference
facts, facts exposed in confirmed request inputs, mapped final claims, and correct
unique final facts. Each set is listed in the report.

The resource graph has 22 fixture entries, 21 reachable entries, and 20 reachable
successful resources. Resource coverage counts successful observations, including
an observation whose subsequent dispatch failed. Information coverage uses only
observations in hashed requests with positive accounted input usage. Uncertain
dispatches are listed separately. Delivery never proves model attention.

A fact is observable only when its selector/value is represented in reachable
observations under that run's representation. Source-only facts and unreachable
routes are excluded from coverage denominators. Whole-inventory assertions can be
unobservable even when many individual members are observable. Information coverage
is a conservative selector-based lower bound, not exhaustive natural-language
entailment. JSON/table/header selectors are deterministic; unrecognized wording can
be missed. Literal selectors are bound to verified reference excerpts.

## Metrics

Every fraction stores `numerator`, `denominator`, `value`, and `exclusions`. A zero
denominator yields null. Counts remain visible even for one finding. Small samples
are descriptive and do not establish population performance.

| Metric | Numerator / denominator | Exclusions and interpretation |
|---|---|---|
| Factual accuracy | Correct findings / correct + incorrect findings | Partial, unknown, unverifiable, unmapped excluded; not whole-report accuracy |
| Factual recall | Correct unique nonconflicting observable facts / all observable established facts | Source-only, unknown and unreachable facts excluded |
| Mapping coverage | Findings with a canonical property and resolved value / all findings | Ambiguous/unmapped values excluded from numerator |
| Unmapped rate | Factually unmapped findings / all findings | Includes unresolved value meaning, even with a candidate property |
| Incorrect assertion rate | Incorrect findings / binary factual findings | Same exclusions as accuracy; unsupported is not necessarily incorrect |
| Unsupported assertion rate | Unsupported epistemic assertions / resolved epistemic judgments | Unreviewed epistemic classifications excluded |
| Citation rate | Findings with citations / all findings | Measures presence, not validity or relevance |
| Attribution accuracy | Valid relevant citations / adjudicated valid, invalid, or irrelevant citations | Missing and unreviewed relevance excluded |
| Support accuracy | Directly supported or reasonably inferred / resolved support judgments | Unreviewed support excluded; separate from truth |
| Appropriate uncertainty rate | Appropriate uncertainty / mapped explicit-null findings | Other values excluded; does not reward generic abstention |
| Overconfidence rate | Incorrect eligible claims with confidence >= 0.8 / eligible claims at that threshold | Calibration exclusions apply; this is a high-confidence error proxy |
| Resource coverage | Successful eligible observed paths / 20 eligible successful paths | Redirects/unreachable paths excluded from denominator |
| Reported resource coverage | Explicitly mentioned eligible resource paths / eligible successful paths | Preserves the original exact path-mention method; not inferred from citations or names |
| Information coverage | Unique observable facts present in confirmed delivered inputs / all observable facts | Conservative extraction; unknown/source-only/unreachable facts excluded |
| Reporting coverage | Correct unique delivered facts reported / facts present in delivered inputs | Correct guesses outside delivered evidence reported separately |
| Original 40 recall | Correct unique original known keys / 40 | Preserves the old reference denominator, under the new mapping policy |
| Brier score | Sum of squared confidence errors / eligible binary canonical claims | Unmapped, nonbinary, conflicting, duplicate, and unreviewed ambiguous findings excluded |
| Correct facts per 1,000 tokens | Correct unique facts * 1,000 / total input + output tokens | Null when tokens are unknown or zero; includes source-correct unsupported facts |
| Correct facts per dollar | Correct unique facts / recorded estimated USD | Null when usage/cost is unknown or zero; no billing guarantee |
| Correct facts per second | Correct unique facts / recorded execution seconds | Null when time is unknown or zero |

Additional counts include unique canonical key/value assertions, duplicates,
contradictory keys/findings, category counts, unresolved review count, and calibration
exclusions by reason. Contradictory keys never earn recall. Finding-level accuracy
retains their factual labels. Calibration uses the first eligible finding per key
in assessment order, excluding subsequent duplicates. Confidence means include
sample counts for all, correct, incorrect, and insufficiently supported findings.
Reviewed and automated judgments are retained separately.

## Independent review

[review.py](../review.py) writes a private Markdown comparison and JSON review packet.
It includes every original finding, confidence/classification, full delivered evidence
once, selector excerpts, reference candidates, automated dimensions, and review reasons.
Run IDs, condition labels, configuration, and artifact paths are omitted from packet
content. Evidence itself can reveal its nature; perfect blinding is not claimed.
Reviewers can see automatic judgments, so anchoring remains a limitation.

Edit a copy of `review.json`. Set `reviewer`, timezone-aware `reviewed_at`, and an
explicit `review_protocol`. For each reviewed item, supply all four verdicts and
notes. Optionally set a canonical key and an explicit `normalized_value` translation.
A correct verdict requires reference-equivalent meaning, not a newly invented fact.
Do not edit original findings or evidence. Untouched items remain automated.

The importer binds decisions to exact evaluation, policy, reference, and delivered
input hashes. It rejects mismatched evidence, missing rationale, invalid labels,
unknown/duplicate IDs, and unsupported correct-value overrides. It writes a new
reviewed revision and preserves the automated report. Unresolved reviewer dimensions
stay excluded from calibration. Reviewer protocol identities must match for pooling.

## Commands and versioning

```sh
python3 -B -m evaluation.catalog --check
python3 -B -m evaluation.evaluate_run baseline-unified-a-01
python3 -B -m evaluation.review baseline-unified-a-01
python3 -B -m evaluation.evaluate_run baseline-unified-a-01 --review PATH_TO_COMPLETED_REVIEW_JSON
python3 -B -m agent.summarize --evaluation-policy v3 RUN_ID_1 RUN_ID_2 RUN_ID_3
python3 -B -m evaluation.aggregate --reports REPORT_DIRECTORY_1 REPORT_DIRECTORY_2
```

All commands are offline. Outputs go under ignored `results/evaluation/`, separated
by policy hash, source-artifact hash, run, and review hash. Identical automated
analysis is reusable without overwriting it. Review packet generation refuses an
existing packet. Reports preserve original comparison counts and finding-level
explanations. Original `evaluation.json` files are never replaced.

Aggregation checks inference protocol, representation, configuration, model, agent
revision, fixture, reference, policy, and reviewer protocol. Incompatible runs retain
individual results but suppress pooled statistics. V3 aggregation reports count,
mean, median, min/max, and sample standard deviation of per-run metrics, alongside
raw ratios for completed assessments. All attempts remain in individual reports and
accounting totals. These are macro statistics, not silently pooled independent findings.
A single run has zero sample deviation by implementation convention, not established
repeatability. Failed runs retain unknown usage and termination counts.

The policy was developed using exploratory pilots. They remain pilots. Review this
candidate, its reference, and the human-review procedure before freezing it with the
agent for a prospective three-run series. Do not change rules between formal trials.
`collection_policy_alignment` checks whether the exact evaluator/reference files
were present in the recorded collection commit and whether that tree was clean.
A retrospective match does not by itself establish preregistration or study approval.
No paid inference, automatic commit, tag, or push is part of evaluation development.

## Historical policies

The frozen v1 adapter and `claim-normalization-v2` remain available for historical
interpretation. [reassess.py](../reassess.py) writes separate v2 reanalysis. Its limited
aliases/health-summary projections do not implement this multidimensional policy.
Original/v2/v3 scores must never be silently pooled or substituted for one another.
