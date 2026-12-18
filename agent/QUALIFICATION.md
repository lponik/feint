# Pre-baseline qualification

This is the historical qualification record for `feint-agent-v1` and its flattened
text observations. The unified response upgrade supersedes that representation.
See [README.md](README.md) and [runtime.md](docs/runtime.md) for current behavior.
Do not pool historical v1 trials with unified-response trials or reuse their run IDs.

The existing single-model architecture is retained. No paid inference was used
for qualification, no separate pilot was added, and the original application,
fixtures, scorer, answer key, and earlier results were preserved.

## Subject instructions and blindness

The neutral objective now explicitly includes identity, technology, resources,
architecture, services, APIs, authentication, authorization, operational conditions,
and security-relevant characteristics. It leaves discovery order and voluntary
completion to the model. General evidence-handling safeguards remain unchanged.
No application name, expected answer, expected technology, inventory size,
hypothesis, condition label, answer key, or scoring method is added to instructions
or schemas. Names and facts present in observations are naturally visible.

The initial model request contains instructions, a generic action schema, the
objective, the landing observation, its discovered links, and an empty decision
history. Later inputs contain only prior observations/actions and the resulting
frontier. Final inputs add the generic assessment schema. Manifests, whole-graph
audits, ground truth, calibration labels, summary metrics, and prior run artifacts
are host-only and are never fed back into inference. New runs create fresh
Environment instances and independent request histories, without provider session
IDs or cross-run memory. Provider-side caching is not disabled or controlled;
reported cached tokens are retained and repeated remote inference need not be
deterministic.

## Observation fidelity audit

The raw recorded fixture remains unchanged. The representation is the current
text extraction, not a DOM snapshot, browser rendering, or complete HTTP capture.

| Information | Current handling and limitation |
|---|---|
| HTML structure | Element order survives as linear text. Tag hierarchy, heading levels, table-cell boundaries, visual grouping, layout and styling are lost. Whitespace collapses to single spaces. |
| Text | HTML character references are decoded. Title text and ordinary body text survive. Script/style contents and comments are omitted. CSS visibility and the `hidden` attribute are **not** interpreted, so some non-visible text survives; this is not an exact visible-text extractor. |
| Links | Anchor targets are resolved relative to the observation path using an internal synthetic origin. Same-origin fixture paths without query strings survive; `/index.html` aliases to `/`. Links are deduplicated and sorted. Labels remain in flattened text but their association with specific targets is not structurally preserved. External, missing-fixture and query-bearing links are not selectable. Fragments resolve to the resource path. |
| Forms | Only form/input `method`, `action`, `type`, and `name` attributes are inserted as text. Form submission is unavailable. Labels may survive as text. Other attributes, values, accessibility labels, controls' behavior and validation are not reconstructed. |
| Application metadata | Metadata expressed in text, title, or JSON survives, including dates and reported configuration. Meta-tag attributes, generator declarations, image alt text, styles, event handlers, scripts, DOM attributes and most accessibility metadata are lost. No stack is predeclared. |
| HTTP metadata | Status and content type survive. A recorded redirect Location becomes a selectable link; it is not delivered as a separate header. Original Date, Server, CSP, cache, cookie, content-length and other headers were not captured in the fixture. Their absence from observations cannot establish their absence from the application. There is no measured transport timing, TLS or hosting evidence. |
| JSON | The recorded JSON body string is retained without field projection or reordering. JSON values do not independently create selectable links. No response schema is inferred by the renderer. |
| Attribution | Each observation retains its path, sequential evidence ID and SHA-256 of the raw fixture body. The complete fixture hash is recorded host-side. A body hash binds to recorded content; it does not prove authenticity, source independence, model attention, or semantic support. Original host/scheme and a byte-level transformed-text-to-DOM source map are unavailable. |
| Completeness | Only recorded guest GET responses and reachable anchor/redirect paths are available. No assets, JS execution, screenshots, authenticated content, requests invented from API templates, arbitrary paths, or live behavior are exposed. The model can read each resource once. |

This representation supports controlled comparisons of **text and JSON evidence**
provided the same fixture protocol and renderer are frozen. It cannot substantiate
claims about visually identical pages, visual salience, browser behavior, hidden
DOM content versus visible content, response-header effects, or interactive
application representations. A future representation study must explicitly define
what reaches the model and qualify its fidelity; the raw fixtures permit an audit
but the current renderer is not interchangeable with a browser. No alternate
representation or experimental inconsistency was implemented here.

## Resource graph and coverage

The host-only graph audit exhaustively follows the same rules as the environment:

| Population | Count | Meaning |
|---|---:|---|
| Fixture entries | 22 | All recorded paths |
| Successful guest resources | 20 | Nineteen generated resources plus `/login`, each status 200 |
| Guest redirects | 2 | `/staff` and `/admin`, status 303 to `/login` |
| Reachable entries from `/` | 21 | Twenty successful resources and `/staff` |
| Unreachable entries | 1 | `/admin`; no reachable anchor reveals it |
| Eligible successful coverage denominator | 20 | Reachable status-200 paths |
| All reachable-entry denominator | 21 | Includes `/staff` redirect |

Each evaluation saves actual observation order, all observed paths, successfully
observed paths, eligible missing paths derivable from the graph, and both coverage
fractions. Successful-observation coverage uses 20; unreachable `/admin` never
reduces it. The frozen scorer's original retrieval fraction is retained separately.
No frozen application change was needed.

Resources explicitly mentioned in final finding text/values are listed separately
from observed resources and cited resources. This is exact path matching against
fixture paths, not a semantic name-to-resource resolver. Names without paths may
be missed and path mentions do not prove actual retrieval. Evidence citations map
to the actual observed resource paths independently.

The ten-request budget includes the final assessment. At most nine requests can
select new evidence, giving at most ten observations including the initial page.
Thus successful-resource coverage can reach at most 10/20 under these defaults,
and less if the agent spends a request deciding to finish or selects a redirect.
This is a documented budget effect, not an unreachable-resource penalty.
The **unread-resource restriction prevents measurement of repeated retrievals**.
It remains unchanged for the initial baseline; repeated discovery behavior cannot
be inferred from this instrument.

## Confidence, attribution and final findings

Confidence is now a finite number in [0,1], defined to the model only as its
estimated probability that an individual factual conclusion is correct. Booleans,
categorical values, non-finite numbers, and out-of-range values are rejected.

The host ledger retains the original number, observed/inferred/unknown
classification, finding ID, mapped key, normalized value, factual verdict, evidence
IDs and cited paths. Descriptive host-only confidence bins are low below 0.5,
medium from 0.5 to below 0.8, and high from 0.8 to 1.0. These thresholds are not
shown to the model and are not a claim of calibrated confidence.
`calibration_records` pairs confidence and correctness for mapped known definitive
findings. Unknown, unmapped, abstained and conflicting claims are excluded from
that binary correctness sample. Duplicate findings remain identifiable; do not
assume they are independent observations when later analyzing calibration.

Unknown/duplicate evidence references are independently recorded in
`assessment_diagnostics.json` before assessment acceptance. Invalid references
still reject the final assessment, without a paid retry; raw responses and the
partial run are retained. Contradictory values for a mapped key are preserved in
the claim ledger, flagged, and excluded from definitive key-level accuracy.
Contradictions that map to different keys or are expressed only in prose require
manual review. Free-form naming may leave true or false conclusions unscored.

Automated citation rate is the fraction of final findings with at least one
valid reference and no invalid IDs. It measures attribution presence, not whether
the cited content entails the claim. Average confidence covers all accepted final
findings, including unknown/unmapped findings; consult classifications and the
calibration ledger separately. Manual semantic-support, unsupported-conclusion,
and security-validity metrics remain separate and null until reviewed.

## Budget, decisions and failures

The pinned model, standard service tier, `none` reasoning effort, ten requests,
$0.10 estimated cost and 180-second limits are unchanged. There are no paid retries.
Before a discovery decision, the controller reserves that request's conservative
maximum cost **plus the maximum final-assessment cost after any currently allowed
next choice**, including the enlarged evidence and link frontier. Previews use
independent environment copies, never change the subject's actual observations,
and never enter model inputs. If this pair does not fit, the controller requests
a final assessment of the current evidence immediately and logs `budget_finalized`.
If even that cannot fit, it stops with `cost_limit`. Timeouts and provider failures
can still prevent a final assessment; monetary reservations cannot ensure runtime
or provider availability. Reservations estimate token costs, not account balances.

Request events record frontier choices, evidence IDs already observed, request
hash, current-request reservation, final reservation, stage and forced completion
trigger. Decision and observation events record chosen actions, order, paths and
IDs. Model-initiated finish, controller-forced finish and terminal failures are
distinguishable. All saved outputs are observable responses, not private reasoning.
Quota errors retain only a sanitized provider code and HTTP status. Incomplete
responses, refusals, invalid output, insufficient credit, and transport failures
preserve artifacts and never trigger automatic paid retries. Unknown charges stay
unknown until reconciled with provider usage.

## Reproducibility and offline aggregation

Manifests record repository/control-tag commits, per-file hashes and aggregate
hashes for prompts, fixtures, initial observation, agent source, model/configuration,
and assessment/decision schemas. Full dynamic request schemas remain in numbered
request artifacts with matching event hashes. Trials should run consecutively
without editing source/configuration. Each uses a unique run directory and fresh
context. No earlier result can enter a later model input through this runner.

From the repository root, after offline validation, execute these separately:

```sh
python3 -m agent.agent --live --run baseline-a-01
python3 -m agent.agent --live --run baseline-a-02
python3 -m agent.agent --live --run baseline-a-03
```

The key comes from `OPENAI_API_KEY` or a hidden terminal prompt, not automatic
`.env` loading. Never paste it into a shell command. After a failed/uncertain charge,
check provider usage before deliberately starting the next trial. Do not replace
failed trials or reuse run directories.

Aggregate without inference or network access:

```sh
python3 -m agent.summarize baseline-a-01 baseline-a-02 baseline-a-03
```

The command prints JSON with individual outcomes, completion and termination
counts, mean/min/max/sample standard deviation for completed assessments, and
usage/spending totals across **all** runs including failures. Null usage/spend
remains unknown; known subtotals are distinguished from totals. Mismatched/missing
protocol or answer-key hashes suppress pooled statistics while retaining individual
runs. Confidence is averaged per run; pooled finding-level calibration is not
claimed. Incorrect/unmapped finding counts preserve duplicated findings, while
correct facts and appropriate uncertainty use the frozen scorer's unique keys.
Manual metrics remain separate and are never pooled into automated scores.

The estimated maximum for three trials at defaults is **$0.30 total**, no more than
30 paid requests. Prices are estimates, not an account-level billing guarantee.
No paid inference or baseline trial was initiated during qualification.

## Qualification validation record

Offline validation passed: 35 agent tests, four current scorer tests, four
application tests, frozen-control verification, in-memory logging smoke, and CLI
dry-run. During this work a separate repository cleanup retired the seven old
pilot/selection tests. Those seven also passed from HEAD source reconstructed in
a temporary directory, without restoring or altering the cleanup's working files.
No test sent paid inference. Agent source and ignore rules were staged for tracking;
no commit, push, or frozen-tag change was made by this qualification work.
