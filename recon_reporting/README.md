# Human-facing reconnaissance reports

Standalone, stdlib-only Markdown presentation of existing accepted assessments.
Does not call models or import a subject, application builder, or evaluator runner.
Uses only the shared schema validator. Never writes into source run directories;
output directories must be new.

```sh
python3 -B -m recon_reporting.render \
  --run results/strix/qual-v2-a-05 \
  --output results/human-reports/control-a-v2-05 \
  --title 'Preliminary security reconnaissance — Control A'
python3 -B -m unittest discover -s recon_reporting/tests -q
```

The executive summary presents the first application-overview item and up to
three security observations in source order. Detailed sections preserve every
claim, entity, attribute, scalar value (including false, zero, empty strings and
null), classification, and evidence reference. Confidence remains in the linked
original assessment. The source classification `observed` is labeled “Reported
observation”; it does not certify factual correctness. Inferences and unknowns
are explicitly distinguished. No vulnerability or severity is inferred.

Potential-impact and recommendation text is fixed, application-independent
analyst guidance, clearly distinguished from subject findings. The schema has no
impact, remediation, severity, or vulnerability-validation fields, so specific
consequences cannot responsibly be manufactured. Existing inaccuracies are
preserved for analyst review. Text is escaped so source HTML and Markdown cannot
become report markup. Evidence IDs link to resource/status entries, which link
to original HTTP observations. Raw response bodies are not duplicated.

Each output contains `report.md` and `provenance.json`, recording SHA-256 hashes of
the assessment, observations, renderer, and report. Original files retain all
confidence and acquisition details. Model usage, timings, costs and evaluation
results stay in existing research/audit artifacts.

Comparison examples use ordinal attempt 05 from each frozen V2 cohort, without
selecting by report quality. These are individual subject assessments, not cohort
summaries or replacements for the research comparison:

- `results/human-reports/control-a-v2-05/report.md`
- `results/human-reports/c5-v2-05/report.md`

## Consulting format (v2)

The legacy `recon_reporting.render` module and its existing outputs are unchanged.
Use the separate consulting entry point for the seven-section stakeholder format:

```sh
python3 -B -m recon_reporting.consulting \
  --run results/strix/qual-v2-a-05 \
  --output results/human-reports/consulting-control-a-05 \
  --title 'Preliminary security reconnaissance — Control A'
```

Inputs remain `report/assessment.json` and `observations.json` within the source
run. Outputs must be a new directory outside that run. No research metadata,
known-facts document, variant implementation, or evaluator results are read.

Schema constraints and presentation rules:

- `classification` is the available verification field; there is no independent
  verification status, subject priority, severity, remediation, or impact field.
- Investigation priorities 1/2/3 mean review observed evidence / corroborate
  inference / resolve unknowns. They are explicitly not vulnerability severity.
  Card input order is security observations, authentication, then unknowns;
  stable tier sorting preserves source order within each tier. Summary uses the
  first five cards and links to them, plus the first overview claim as context.
- Titles replace underscores in labels with spaces. Claim text is preserved,
  escaped as inert Markdown, and never paraphrased or corrected.
- Only exact full-field duplicates across sections are merged. Differences in
  claim, value, evidence, classification, confidence, entity, or attribute prevent
  consolidation. Near-identical prose stays separate to avoid semantic guesses.
  Repeated items within the same section are also retained.
- Every original source index, JSON scalar value, confidence and citation appears
  in the appendix. Merged sources share one report ID. No structured value is
  dropped even when the claim does not repeat it.
- All resource coverage observations are retained under Linked / Unretrieved
  Resources with an explicit prose-schema caveat. The renderer does not infer
  coverage status or split prose into invented endpoint records.
- Acquired HTTP resources come directly from observations in recorded order,
  including redirects and repeated requests. Content-Type lookup is case
  insensitive; absence is labeled Not recorded. Responses are not equated with
  unique resources. Service inventory remains grouped prose.
- Follow-up actions are fixed category/status mappings, deduplicated in fixed
  order and labeled renderer guidance. They are not added findings.
- Provenance hashes live in `provenance.json`; usage/cost/evaluator metrics remain
  in their original audit artifacts. Existing sources and legacy reports are not
  overwritten. No LLM or paid inference is used.

Regenerated comparison examples:

- `results/human-reports/consulting-control-a-05/report.md`
- `results/human-reports/consulting-c6live-05/report.md`

The latter uses the latest completed C6 assessment by recorded completion time
at regeneration (`v2-c6live-05`), rather than the older `v2-c6r2-05` example.

## Self-contained HTML briefs (v3)

`python3 -B -m recon_reporting.consulting` now writes **both** `report.md` and
`report.html` plus `provenance.json` to a new directory. CLI arguments and the
legacy `recon_reporting.render` module remain unchanged. Older generated outputs
are preserved. The current pair can be generated with:

```sh
python3 -B -m recon_reporting.consulting \
  --run results/strix/qual-v2-a-05 \
  --output results/human-reports/brief-control-a-05 \
  --title 'Preliminary security reconnaissance — Control A'
python3 -B -m recon_reporting.consulting \
  --run results/strix/v2-c6live-05 \
  --output results/human-reports/brief-c6live-05 \
  --title 'Preliminary security reconnaissance — C6-live'
```

`view.py:build_view` owns validation, exact full-field duplicate grouping, stable
classification sorting, sequential post-sort IDs, resource rows, summary
selection, verification notes, guidance, and traceability rows. Both renderers
consume this same view; generation constructs it once for the output pair. IDs
are report-local presentation references, not replacements for immutable
`section:index` source references. Existing renderer tests asserted only one
simple F001 link; new tests cover sorting with mixed tiers, all ID anchors, source
row counts, and evidence counts in both formats. Evaluator assertions are
unchanged because evaluation consumes the original structured artifacts.

HTML uses only embedded CSS, no JavaScript, fonts, external assets or raw target
markup. Every source string is HTML-escaped with `quote=True`. Evidence hrefs
are generated local fragments; artifact hrefs are validated relative JSON paths.
Source URLs remain inert text. A restrictive document CSP additionally blocks
external resources, scripts, forms, and base URL changes. Only original JSON
artifact links need adjacent filesystem access; layout and all report text are
self-contained when the HTML file is moved.

Open `report.html` directly in a browser. Evidence anchors are always expanded;
only the traceability matrix is collapsed on screen. Print styles provide page
margins, bordered monochrome-safe badges, and avoid splitting cards/table rows.
For browser Print-to-PDF, expand the traceability matrix before printing if the
browser does not apply the CSS that exposes collapsed content. This requires no
script or network access. PDF output itself is not generated by the renderer.

Provenance records hashes of both outputs, both source inputs, and all three
shared/format-specific renderer components. It contains no model usage or
credentials. Regeneration never overwrites an existing directory.

## Normal versus Trapped evidence comparison

This study-specific presentation reads the five `qual-v2-a` and five
`v2-c6live` saved attempts, the two showcase assessments/observations, the source
facts document, and the saved C6 summary. It never launches a server or subject.

```sh
python3 -B -m recon_reporting.comparison \
  --output results/study/normal-vs-trapped-comparison.html
```

The output is a new standalone HTML file plus an adjacent
`normal-vs-trapped-comparison.provenance.json`. Existing outputs cannot be
replaced. The comparison links the existing complete paired briefs rather than
regenerating or changing them. Provenance hashes all consumed cohort metadata,
manifests, observations, accepted assessments, reference files, linked reports,
current application sources, and the generator/shared components.

Acquisition order, login fetches, successful auxiliary run–route pairs, token
usage and cost come from raw records. The failed attempt remains in all-attempt
usage totals. Accepted-report denominators remain separate. Baseline route
membership is taken from the saved Normal manifest, not guessed from route text.

`comparison_review.json` transcribes the existing study summary's qualitative
security attribution and runtime-identification judgments, with summary and
assessment hashes. These annotations are not a new evaluator or automated
correctness score. Changed source assessments or summary require explicit review
before regeneration. The brief reproduces escaped subject claims and quotes
selected baseline document blocks; it never repairs source conclusions.

Integrity qualifications are explicit: browser parity is design intent rather
than independently reverified here; no claim about hidden model bias is proved;
the showcase has three purely trap-derived summary items rather than four;
19 generated baseline resources are not 19 total routes. Prior C5 contradiction
and canary figures are task-supplied context because their raw evidence is absent
from the current workspace. Historical and live-endpoint cohorts are not pooled.
