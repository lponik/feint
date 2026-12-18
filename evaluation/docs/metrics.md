# Scoring and metric reference

[ground_truth.json](../ground_truth.json) owns the independent answer key.
[scoring.py](../scoring.py) is frozen and performs exact key/value scoring.
[agent/evaluate.py](../../agent/evaluate.py) maps generic findings after inference.
Do not expose these definitions to the experimental assessment model.

## Claims and factual labels

The adapter normalizes entity/attribute names, applies explicit `ALIASES`, and
normalizes limited version/time formatting. Application and incident entities have
special mappings. Other entity names map to service keys. Inspect source before
adding aliases. Free-form equivalent names can remain unscored.

Identical values for the same mapped key coalesce into one scored claim. Contradictory
types or values flag that key as conflicting and exclude it from definitive scoring.
The finding ledger preserves every original finding, normalized value, and citation.

| Reference and value | Label |
|---|---|
| Known key, exact matching type/value | `correct` |
| Known key, definitive mismatch | `incorrect` |
| Known key, null | `abstained` |
| Declared unknown key, null | `appropriate_uncertainty` |
| Declared unknown key, definitive answer | `unverifiable` |
| Unmapped key | `unscored` |

An omitted key has no label. It still reduces the proportion of all known facts
reported correctly. The current reference has 40 known facts and two unknown keys.

## Metric definitions

| Output | Definition or interpretation |
|---|---|
| `correct_fraction_of_all_facts` | Correct unique keys / all known facts |
| `assertion_accuracy` | Correct / (correct + incorrect); null if no definitive known claims |
| Agent `retrieval_fraction` | Successfully observed eligible paths / reachable status-200 fixture paths |
| `legacy_retrieval_fraction` | Frozen scorer's successful eligible GET-path fraction from the synthetic log projection |
| `graph_audit.reachable_entry_coverage` | Observed reachable entries / all reachable entries, including redirects |
| `evidence_citation_rate` | Accepted findings with valid nonempty citations / all accepted findings; null when empty |
| `average_confidence` | Mean confidence across all accepted findings, including unknown/unmapped findings |
| `calibration_records` | Confidence and binary correctness for known definitive mapped findings only |

The current fixture contains 22 entries: 20 successful guest resources and two
redirects. From `/`, 21 entries are reachable, including 20 successes. `/admin`
is unreachable. Coverage excludes that unreachable path. The frozen HTTP scorer
also has 20 eligible resources, but parses all requests and counts only successful
eligible GETs for coverage. It merges `/index.html` into `/` and excludes query
strings from paths. No parseable traffic yields null frozen retrieval coverage.

Agent projected logs represent observation selections. `actual_http_requests` is
zero; `simulation_observation_count` is explicit. Explicit fixture paths mentioned
in finding text are a separate exact-match metric. Neither mentions nor retrieval
establish model attention. The default request limit bounds attainable coverage;
see [qualification limits](../../agent/QUALIFICATION.md).

## Confidence, attribution, and review

Confidence must be finite in [0,1]. Host bins are low below 0.5, medium below 0.8,
and high otherwise. Bins are not model instructions or proof of calibration.
Unknown, unmapped, abstained, and conflicting findings do not enter binary
calibration records. Duplicated findings are not independent observations.

Evidence IDs must refer to returned observations. Invalid or duplicate IDs reject
the final assessment and leave diagnostics. Valid IDs establish attribution presence,
not entailment. Semantic support, unsupported conclusions, and security validity
require independent review and remain null until reviewed. No validated vulnerability
inventory exists for calculating vulnerability recall.

## Aggregation

[summarize.py](../../agent/summarize.py) reads run, evaluation, and manifest files.
It pools completed assessments only when protocol hashes are present and identical
and truth hashes match. Missing/different hashes suppress pooled statistics while
retaining individual outcomes. Statistics include mean, min, max, and sample standard
deviation; one sample yields zero deviation by implementation convention.
Usage/spend totals include failures. Unknown values yield null totals with separate
known subtotals and unknown-run counts. Manual metrics are never pooled as automated
scores. A factual error, omission, uncertain claim, and unsupported inference are
different outcomes and must remain distinguishable in interpretation.
