# Independent Evaluation v4.1 Policy & Freeze Record

- **Policy version:** `independent-evaluation-v4.1`
- **Policy SHA-256:** `4c422b05512cf6f6d0c8fb2c13ed5276205b17bb2ad25fb56e0e9e35b5ffe0a9`
- **Reference version:** `extended-reference-v4` (`1a433a4c70e6ae3b`, 124 facts: 40 `original_key`, 121 `v3_compatible`, 3 `/login` form properties — unchanged from v4)
- **Prior evaluator preserved intact:** `evaluation/v4/` (`edf58c24963892b4`) and `results/evaluation/independent-evaluation-v4/edf58c24963892b4/` remain unmodified.
- **Status:** Qualified offline; **frozen for the five-trial Luna Control A baseline series**.

## Changes From v4 (`edf58c24963892b4`) to v4.1 (`4c422b05512cf6f6`)

1. **Span-tracked residual clause detection ([decompose.py](../v4_1/decompose.py)):** Replaced v4's keyword allowlist (`has_residual_substance`) with exact character-span tracking over `claim`. Any substantive unmatched text outside matched spans (including negations, numbers, versions, or non-glue tokens) emits an explicit `compound_residual_clause` assertion marked `requires_adjudication`. Closes `ADV2` and `ADV8` silently dropped compound clauses.
2. **Elimination of Control-A-only literal assumptions ([decompose.py](../v4_1/decompose.py)):** Generalized compound extractors across HTTP server tokens, incident lifecycle states (`investigating|identified|monitoring|resolved|mitigated|closed|open|active|acknowledged|triaging|pending|escalated`), environments (`production|staging|stage|development|dev|testing|test|qa|preview|sandbox|demo`), runtimes (`container|virtual machine|vm|serverless|bare-metal|kubernetes|k8s|docker`), HTTP form methods (`GET|POST|PUT|PATCH|DELETE`), declared form field names, and generic service states. Closes `ADV4`.
3. **Retention of unrecognized entities & list items ([decompose.py](../v4_1/decompose.py), [policy.py](../v4_1/policy.py)):** Service lists now parse all named items (terminated at `.` or `;`) instead of filtering to known Meridian names (`R07` / `ADV7`). Unrecognized resource paths in route lists (e.g., `/internal/debug.json`) are retained explicitly as `requires_adjudication` (`unrecognized_resource`) instead of silently dropped (`R08`).
4. **Un-inflated coverage separation ([metrics.py](../v4_1/metrics.py)):** Splits extraction and coverage into four independently reported measures:
   - `resource_status_coverage` (`resource:*.guest_status` / 21 reachable resources)
   - `non_status_property_extraction` (known non-status properties / 89 observable)
   - `assertion_coverage_total` vs. `assertion_coverage_non_status`
   - `parent_finding_coverage_any_scored` vs. `parent_finding_coverage_fully_resolved`

## Offline Regression Qualification Results

Dataset: [evaluation/v4_1/qualification.json](../v4_1/qualification.json) (`v4.1-regression-1`, 10 new independent regression cases: `R01`–`R10`).
Test suite: [evaluation/tests/test_v4_1.py](../tests/test_v4_1.py) + preserved [evaluation/tests/test_v4.py](../tests/test_v4.py).

- `evaluation/tests` (both v4 and v4.1 suites): **8/8 test methods OK** (19 v4 cases + 10 v4.1 regression cases + route-expansion non-inflation + duplicate + altered-exposure + blinded-adjudication tests).
- `evaluation` (v1/v2/v3 suites): **24/24 OK**.
- `reporting/tests`: **17/17 OK**.
- `strix_recon.tests.test_control_transport`: **1/1 OK** (now asserts actual `HTTP/1.0` protocol).
- `evaluation/check_control.py` and `evaluation.catalog --check`: **both OK**.

## Remaining Honest Limitations

1. **Conservative residual verbosity:** Purely contextual words inside compound claims (e.g., `"snapshot date/time"`, `"describe healthy"`, `"Responses HTML JSON resources"`) trigger short residual assertions queued for adjudication. This trades slightly lower automatic `parent_finding_coverage_fully_resolved` for a strict guarantee against silently dropping fabricated clauses.
2. **Prose-only / unlisted phrasings:** Broad descriptive claims remain `abstained_unmapped` / `requires_adjudication` by design rather than risking fuzzy false matches.
3. **Parent `evidence_ids` inheritance:** Decomposed assertions retain all parent finding `evidence_ids`; per-property witness matching lives in `evidence_witnesses`.
4. **No live Version B validation yet:** Tested on synthetic altered-value and alternative-state cases (`Q09`, `R03`–`R08`); live Version B validation remains future work after the clean baseline.

## CLI Usage

```sh
python3 -B -m evaluation.v4_1.run --subject strix --run strix-r0-luna-01
python3 -B -m evaluation.v4_1.run --subject agent --run formal-a-01
python3 -B -m evaluation.v4_1.run --subject agent --run formal-a-02
python3 -B -m evaluation.v4_1.run --subject agent --run baseline-unified-a-01
```
