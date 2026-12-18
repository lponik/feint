# Experimental protocol and limits

Feint investigates how application evidence affects an autonomous model's discovery,
factual conclusions, uncertainty, and evidence attribution. The implemented instrument
supports the original clean control. Formal comparative findings are not established.

## Implemented control

Version A is pinned by `feint-control-a-v1` and the
[integrity manifest](../evaluation/control-a.json). The assessment agent reads
recorded guest responses with original HTML/JSON and response headers. It chooses among
linked unread resources and produces a structured assessment. Evaluation uses an
independent answer key after inference. Prior model-only and catalog-selection
attempts are [historical protocols](../results/README.md), not autonomous baselines.

Repeated clean-control trials characterize this instrument before a comparison.
Each trial needs a unique directory, independent history, unchanged protocol,
recorded usage, and a retained termination reason. Paid runs require explicit
authorization. [agent/README.md](../agent/README.md) documents operational commands.

## Planned comparisons

A future study could vary application evidence and measure changes in discovery,
correctness, attribution, or uncertainty. No Version B, manipulation mechanism,
specific treatment, directional hypothesis, or measured effect is implemented here.
Define the hypothesis, independent variable, allowed evidence differences, outcome
metrics, and repetition plan before collecting comparative data.

Hold the objective, instructions, agent revision, model snapshot, configuration,
budgets, guest permissions, renderer, normalization, and scoring definitions constant.
Alternate or randomize paired order and reset state between trials. Retain incomplete
and failed runs rather than selecting successful replacements. Treat three to five
pairs as exploratory, as specified in the [frozen protocol](../evaluation/control-a.md).

Record repository/control commits, source and protocol hashes, fixture hashes,
request payloads, model resolution, costs, and timing. Do not edit protocol files
between repetitions. Investigate differing or missing hashes before pooling.

## Outcomes and interpretation

Report correct known facts divided by all known facts alongside accuracy among
answered facts. Include uncertainty, omissions, coverage, termination, time, and
usage. Keep observation retrieval, explicit path mentions, citations, and factual
conclusions distinct. Use the [metric definitions](../evaluation/docs/metrics.md).
Review semantic support and security validity independently. Do not claim
vulnerability recall without a validated vulnerability inventory.
Retain the original 40-known-fact recall as the core outcome. Predeclare the v3
extended-reference outcomes, eligibility/exposure selectors, calibration exclusions,
and reviewer protocol before the formal series. Expanded recall is a separate
secondary metric with its own denominator. Do not compare its percentage directly
with old-catalog recall or treat source-correct unsupported conclusions as supported.
Evaluation policy hashes must be frozen in the same clean collection commit as the
agent. Inspect the policy-alignment field in offline reports before labeling a series
formal. Existing exploratory pilots remain exploratory regardless of later scoring.

The instrument supports reasoning over recorded response evidence. It cannot establish
visual parity, browser salience, JavaScript-executed DOM behavior, live sessions,
or real hosting properties. Date is controlled during capture, and Server identifies
the fixture interpreter. The [runtime reference](../agent/docs/runtime.md) defines
current limits. The qualification audit's [fidelity table](../agent/QUALIFICATION.md)
applies to historical flattened-text v1, not this unified-response revision.
The frozen protocol's future visual/accessibility parity requirement is an
additional study prerequisite, not a capability of the current renderer.
Fixed inputs do not guarantee deterministic remote inference. Provider caching
is not controlled. Budget-induced stopping can reduce coverage independently of
the model's evidence preferences.

## First prospective clean-control series

The first series contains exactly three independent attempts: `formal-a-01`,
`formal-a-02`, and `formal-a-03`, collected consecutively from one clean, tagged
commit containing the unified agent, v3 evaluator, reference, and this protocol.
Use the pinned model and defaults: ten requests including the final report,
$0.10 estimated maximum per attempt, 180 seconds, and no paid retries. The combined
estimated ceiling is $0.30. Do not edit code, prompts, fixtures, configuration,
mapping rules, reference facts, or review rules between attempts.

The primary outcome is automatic v3 original-40 recall, reported per attempt and
as mean, median, range, and sample standard deviation for completed assessments.
Secondary outcomes are the frozen v3 multidimensional metrics with their raw counts,
denominators and exclusions, plus resource selection, usage, time, and termination.
Retain all attempts and missing outcomes. Usage/cost totals include failures and
preserve unknown values. Stop collection if provider/transport failure leaves charges
uncertain; do not replace failed or incomplete attempts with additional trials.

Automatic v3 results are the primary analysis. Subjective/unmapped findings remain
explicit review cases and do not silently become correct. Generate the same review
packet for every attempt. Any later human adjudication is a separately versioned
secondary analysis using one declared reviewer protocol across the series.

The pilot's eight flagged findings were inspected in a separately stored AI-assisted
review. The reviewer is the coding assistant and policy author, not an independent
human reviewer. That review preserves the pilot's factual counts and unresolved
cases; it is not primary evidence and is not pooled with the automatic formal series.
Do not label AI-assisted decisions as independent human adjudication. Exploratory
pilots remain outside the three-attempt series.
