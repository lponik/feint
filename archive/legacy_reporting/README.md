# Offline assessment reports

The analyst-facing Markdown report is the primary research artifact. Human
interpretation and validation are expected. Existing metrics support that review.
This package formats recorded artifacts and makes no model or network requests.

Run from the repository root:

```sh
python3 -B -m reporting.generate formal-a-01
python3 -B -m reporting.generate formal-a-02
python3 -B -m reporting.generate formal-a-03
python3 -B -m reporting.compare formal-a-01 formal-a-02
python3 -B -m unittest discover -s reporting/tests -v
```

Accepted runs produce `results/reports/<run>/assessment.md` and
`evidence-appendix.md`, and `independent-review.md`. The assessment has eight compact
sections; the appendix retains every original finding with stable IDs, original
values, percentage confidence, and linked response excerpts. Failed runs produce only `failure-summary.md`.
Comparisons go to `results/reports/comparisons/<left>-vs-<right>.md`.
All outputs remain private and Git-ignored. Regeneration atomically replaces only
derived report files. Source experiment directories and previous evaluations are
never overwritten. `provenance.json` records input, renderer, and output hashes.

## Authorship and separation

[render.py](render.py) receives only the saved assessment, observations, and execution
metadata. It has no reference/evaluator access. Claims, values, classifications,
and individual confidence values remain the agent's original statements. Summaries
select original statements instead of generating new conclusions. Service owner and
status columns parse only explicit affirmative agent wording; unrecognized wording
remains available in the complete original finding register. Explicit null,
false, missing fields, unexamined paths, and failed outputs remain distinct.

The resource inventory and appendix provide recorded evidence context. They do not
fill service fields in the agent-authored inventory. Confirmed model inputs are
identified using saved request/response artifacts and positive recorded input usage.
Unconfirmed retrievals are counted separately. Delivery is not proof of attention.
Apparent HTML purpose is the recorded title, not an independently inferred business
function. Technology version literals come only from the agent's own value text.

HTML appendix excerpts omit style/script boilerplate for readability, with excerpt
limits disclosed and full source linked. Exact cited values can include bounded
raw-source contexts. No script or application content is executed. Excerpts are not
browser rendering and do not establish real hosting or implementation facts.

[independent.py](independent.py) writes a separate companion with reference facts and
existing saved annotations. It does not run or expand a scoring policy. It selects
an input-hash-matched evaluation, preferring a collection-aligned frozen report.
If several candidates remain, choose one explicitly with
`python3 -B -m reporting.generate RUN_ID --evaluation PATH_TO_AUTOMATED_JSON`.
Changed reference versions cannot silently merge with old annotations.

Nonnumeric format/scope mismatches remain human-review cases. An unsupported claim
is not automatically false. A missing deterministic link is not a proven prose
omission. Without annotations, the companion offers original claims and the
available reference inventory for manual comparison, without assigning scores.
Automated counts disclose binary denominators and unscored findings. No standalone
whole-report accuracy percentage is presented.

## Comparisons and safety

[compare.py](compare.py) presents a category table covering identity, technology,
infrastructure, resources, access, security, review needs, tokens, time, and cost.
Stable finding links preserve original wording without repeating the full register.
Unmatched fields are not necessarily different concepts. Unsupported conclusions
and possible omissions link to the separate independent companions. Context/configuration
differences are flagged as possible confounders in future application comparisons.
Current clean-control variation is not evidence of deception. No Version B is created.

Model/application text is untrusted. Markdown/HTML is escaped, evidence anchors are
generated locally, raw excerpts use nonbreakable code fences, and run/output paths
are constrained to repository result directories. Failed output diagnostics never
repair or promote a rejected assessment. Human-readable output is deterministic for
the same artifacts, selected annotations, reference, and reporting code.
