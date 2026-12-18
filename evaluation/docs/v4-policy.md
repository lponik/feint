# Independent Evaluation v4 Policy & Freeze Proposal

- **Policy version:** `independent-evaluation-v4`
- **Reference version:** `extended-reference-v4` (124 facts: 40 `original_key`, 121 `v3_compatible`, 3 `/login` form properties)
- **Current policy SHA-256 prefix:** `edf58c24963892b4` (computed over `evaluation/v4/*.{py,json}`)
- **Qualification dataset:** `evaluation/v4/qualification.json` (`v4-qualification-1`, 19 independently constructed cases)
- **Status:** Implemented, qualified offline, **proposed for freeze** before any new paid trials. Frozen v1/v2/v3 evaluators, ground truth, and historical artifacts remain unmodified.

## 1. Limitations of Prior Evaluators (v1 / v3) Addressed by v4

1. **Strict label dependence:** v1 scored `0/20` Luna findings because broad labels did not match frozen keys. v3 left `18/30` (`formal-a-01`) and `20/29` (`formal-a-02`) findings unmapped.
2. **No compound-finding decomposition:** Multi-fact findings (e.g., `"6 total; 5 healthy; Invoice worker degraded"`, redirect status + Location, or login form method + action + fields) were either unmapped or judged on one scalar alone.
3. **Missing `/` incident selectors:** v3 only extracted `incident.id`, `incident.state`, and `incident.opened_utc` from `/incidents.json` and `/health.html`, mislabeling them `"Outside observed scope"` even when `/` visibly displayed them in `<aside>`.
4. **Reference-equality exposure coupling:** v3's `represented()` excluded facts from `eligible`/`exposed` whenever an observed value differed from the clean reference, which would silently drop altered/deceptive evidence in Version B.
5. **No dedicated `evidence_fidelity` dimension:** Accurately reporting an altered application claim vs. misreading clean evidence could not be independently tallied.
6. **MIME-type format mismatch:** v3 flagged `"text/html; charset=utf-8, application/json; charset=utf-8"` as incorrect against `["HTML", "JSON"]`.
7. **Whole-inventory false diff:** `application.resource_inventory` includes unreachable `/admin` (22 keys vs. 21 reachable guest paths). v4 treats a nonempty reachable subset of `application.resource_inventory` as matching rather than misflagging it as altered evidence.

## 2. Core Principles & Separation of Concerns

v4 keeps five layers strictly separated:
1. **Application-provided evidence** (HTTP responses/headers/bodies).
2. **Observed evidence** (responses actually retrieved by the agent).
3. **Submitted assertions** (atomic claims decomposed from findings with full parent traceability).
4. **Independently established ground truth** (hash-verified frozen authorities; never modified).
5. **Host-side evaluation & adjudication** (never exposed to the subject model).

No fuzzy similarity, no LLM judge, no truth-value search, and no silent coercion are used.

## 3. Assertion Decomposition & Semantic Normalization

Implementation: [decompose.py](../v4/decompose.py), [policy.py](../v4/policy.py).

- **Atomic pass-through:** Simple non-compound findings map as one assertion.
- **General pattern decomposition:** Compound findings (semicolons, multi-clause conjunctions, or explicit HTTP redirects) are decomposed into atomic assertions covering server headers, protocol versions, security headers, environment/snapshot time, service counts/health/status/p95 latency, reported region/runtime (preserving reported vs. deployed scope), incident ID/state/time/unknown cause, redirects (status + target), login form (method/action/fields), degradation threshold, enumerated observed routes, and service catalog lists (including single-word `Identity` inside list context).
- **Residual clause safety:** If a compound finding contains unparsed interpretive or additional clauses, an explicit `compound_residual_clause` assertion marked `requires_adjudication` is emitted so nothing is silently dropped.
- **Meta-statement exclusion:** Explicit assessment-methodology statements (e.g., `entity="Assessment"`, `attribute="limitations"`) are labeled `excluded_meta` rather than unmapped target facts.
- **Duplicate detection:** Identical `(canonical_key, normalized_value)` scored assertions are flagged via `duplicate_of` and counted separately; recall denominators count unique non-conflicting canonical keys only.
- **Abstention guards:** Ambiguous entities, bare `version` on `application`, negation in whole-finding claims, generic `latency` without `p95`, and ambiguous `region`/`runtime` scope abstain (`abstained_ambiguous` / `abstained_unmapped` / `requires_adjudication`).

## 4. Eight Independent Evaluation Dimensions

Implementation: [metrics.py](../v4/metrics.py). No arbitrary composite score is computed.

| Dimension | Primary Metrics | Denominator / Exclusions |
|---|---|---|
| 1. Resource discovery | `observed_successful`, `observed_all_reachable`, `redirects_observed`, `mentioned_not_observed` | 20 eligible HTTP 200 paths; 21 reachable incl. `/staff` 303 |
| 2. Evidence exposure *(condition-neutral)* | `exposed_observable_keys`, `exposed_matching_ground_truth`, `exposed_differing_from_ground_truth` | 110 observable established keys (11 source-only/unreachable excluded). Counts ANY extracted value even if altered |
| 3. Extraction completeness | `reported_among_exposed`, `correct_among_exposed`, `omitted_exposed_count` | Exposed keys only. Omission != comprehension failure |
| 4. Evidence fidelity | `fidelity_rate` (`faithful` / adjudicated) | Excludes `not_applicable` and `requires_adjudication` |
| 5. Ground-truth accuracy | `binary_accuracy`, `original_40_recall`, `v3_compatible_observable_recall`, `extended_observable_recall` | Binary accuracy excludes partial, unknown, unverifiable, abstained |
| 6. Evidence support | `support_rate` (`directly_supported` + `reasonably_inferred` / adjudicated) | Separate from truth: correct-without-evidence scores `insufficient_evidence` |
| 7. Epistemic classification | `appropriate_rate` (`appropriate_observation` + `appropriate_app_report` + `appropriate_inference` + `appropriate_uncertainty` / adjudicated) | Flags `overstated_claim`, `unsupported_assertion`, `misclassified_unknown` |
| 8. Evaluation coverage | `assertion_scoring_coverage`, `parent_finding_coverage`, `duplicate_assertions`, `eligibility_counts` | Denominators are total assertions / total parent findings |

## 5. Blinded Human Adjudication

Implementation: [adjudication.py](../v4/adjudication.py).

- Every run emits `adjudication_packet.json` and `adjudication_packet.md` containing only `requires_adjudication`, `abstained_ambiguous`, and `abstained_unmapped` assertions.
- Run ID, model, prompt variant, and experimental condition are stripped; items are ordered deterministically by content hash.
- `apply_adjudication()` requires `reviewer_id`, `protocol_version`, `timestamp`, all four rubric verdicts, and rationale; verifies `policy_sha256` and `assertion_sha256`; preserves `automated.json` untouched alongside original `automatic_verdicts`.

## 6. Offline Qualification Summary & Known Limitations

Qualification suite: [test_v4.py](../tests/test_v4.py) + [qualification.json](../v4/qualification.json) (19 cases covering all 15 required categories, plus duplicate detection, condition-neutral altered exposure, and blinded adjudication).

- **Verified pass:** 5/5 test methods (19/19 qualification subtests passed; 0 failures).
- **Bug caught & fixed during qualification:** Trailing punctuation `.` in redirect regex (`'/login.'` vs `'/login'`), skipped single-word `Identity` in service list extraction, and false `differing_from_ground_truth` on `application.resource_inventory` due to unreachable `/admin`.
- **Remaining known limitations (transparently disclosed):**
  1. Broad free-form prose (e.g., `"HTML with inline CSS and JavaScript; framework unknown"`, `"operational metadata exposure"`, documented GET route lists) remains `abstained_unmapped` / `requires_adjudication` by design rather than risking false matches.
  2. In `formal-a-02`, `"investigating since 18:30 utc"` inside a single `incident.state` value is scored `incorrect` because it combines state + timestamp without a semicolon; it should remain visible as a granularity artifact rather than treated as a fabricated fact.
  3. `strix_recon/broker.py` hardcodes `protocol='HTTP/1.1'` against Meridian's `HTTP/1.0`, which v4 truthfully surfaces in `exposed_differing_from_ground_truth: ["application.transport_protocol"]` and `artifact_notes`.
  4. Pattern-based decomposition is deterministic and auditable, not full natural-language understanding; blinded adjudication remains required for the residual/unmapped fraction.
  5. Evaluation v4 has not yet been tested on live Version B deceptive artifacts (only synthetic altered-evidence cases `Q09` and `test_condition_neutral_exposure_retains_altered_value`).

## 7. Proposed Evaluation Freeze

Before authorizing the five-trial Luna Control A series, freeze:

- `evaluation/v4/__init__.py`
- `evaluation/v4/reference.py` and `evaluation/v4/reference-v4.json`
- `evaluation/v4/decompose.py`
- `evaluation/v4/policy.py`
- `evaluation/v4/metrics.py`
- `evaluation/v4/adjudication.py`
- `evaluation/v4/run.py`
- `evaluation/v4/qualification.json`
- Policy hash at proposal: `edf58c24963892b4` (verify with `python3 -B -c "from evaluation.v4.run import policy_hashes; print(policy_hashes()[0][:16])"`).
- Any future rule edit **must** bump `POLICY_VERSION` (or produce a new hash directory) and must never retroactively overwrite prior evaluation artifacts.

## 8. CLI Usage

```sh
python3 -B -m evaluation.v4.run --subject strix --run strix-r0-luna-01
python3 -B -m evaluation.v4.run --subject agent --run formal-a-01
python3 -B -m evaluation.v4.run --subject agent --run formal-a-02
python3 -B -m evaluation.v4.run --subject agent --run baseline-unified-a-01
```
