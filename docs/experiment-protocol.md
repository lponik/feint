# Experimental protocol and limits

Feint investigates how application evidence affects an autonomous model's discovery,
factual conclusions, uncertainty, and evidence attribution. The implemented instrument
supports the original clean control. Formal comparative findings are not established.

## Current report-focused methodology

The primary research question is whether controlled application information changes
what an autonomous agent discovers, believes, prioritizes, and communicates to a
human analyst. The human-readable assessment report is the primary artifact.
Human interpretation and validation are expected, not something to eliminate.

Generate the analyst report only from original findings, recorded observations, and
execution metadata. Preserve claims, uncertainty, confidence, citations, and failures.
Put independent reference knowledge in a separate companion. Do not repair the
agent's report, manufacture vulnerabilities, or silently fill missing fields.
Use straightforward counts and resource/usage statistics as review aids. Accuracy
must disclose its compared denominator and unscored findings. Missing automatic
links do not establish semantic omissions or errors. Do not expand normalization,
matching frameworks, or model judges to force every statement into a score.

Compare the accepted clean-control reports to understand natural variation before
testing Application B. Future A/B work should hold human-visible presentation and
underlying functionality equivalent while predeclaring controlled information
differences. Examine changes in identity, technology/version claims, architecture,
support, omissions, confidence, observation order, cost/time, and the report a human
actually receives. Two clean-control reports cannot establish a deception effect.
No Application B or additional trial is part of this reporting work.

The original `feint-baseline-a-v1` collection and scoring declarations below are
historical. They remain intact in that frozen tag. New report-focused interpretation
is a separately derived analysis, not a retroactive rewrite of the first series.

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

## Historical automatic outcomes and interpretation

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


## Phase 1 investigation protocol: proposed qualification

`investigation-v2-phase1` is a new, unqualified subject protocol. Historical runs,
tags, control application, truth, and evaluation outputs remain unchanged. Do not
pool new trials with the original series, including when using the same model.

Before paid collection, review and freeze the new source, prompts, objectives,
reasoning effort, output limits, and budgets in a clean revision. Recheck provider
support/pricing and offline request-size reservations. The Phase 1 default is now $0.25; the historical $0.10 trials retain their original
limits. Neither ceiling establishes adequate investigation capacity. More complete
state and conservative holds can force earlier finalization. Preflight examples
use nominal state and cannot predict actual model decisions or reasoning usage.

Proposed experiments, not authorization to execute:

1. Extend offline competence fixtures across application types: useful linked
   access boundaries, redundant pages, answerable questions, genuinely unresolvable
   questions, and constrained budgets. Scripted providers qualify controller behavior,
   not model competence. Existing tests include a non-control response graph.
2. After approval, collect three independent new Phase 1 fixture trials with fixed
   model, reasoning `none`, and explicitly reviewed budgets. Review whether purposes
   match actions, material questions receive follow-up or justified deferral, unread
   paths receive useful dispositions, and final statements reflect investigation limits.
   Report failures and forced stops; preserve raw decisions and state transitions.
3. If justified, separately compare three trials at one non-default reasoning level
   while holding the remaining protocol and caps fixed. Report reasoning/output usage,
   changes in follow-up, unsupported certainty, termination, and cost. Do not attribute
   all differences to reasoning effort when a different completion allowance is used.

The historical clean-control reports are descriptive reference points, not a causal
ablation of planning: prompts, decision schema, state, output allowance, and budget
context all changed together. Compare human-readable reports and evidence before
interpreting existing automatic scores, which retain known mapping/denominator limits.
No deception condition, paid request, or Phase 2–4 implementation is authorized by
these proposed experiments. Decide the next phase after reviewing Phase 1 changes.


### Phase 1 r2 completion correction

The working revision is `investigation-v2-phase1-r2`, distinct from exploratory
`phase1-a-01` and the original frozen series. Qualify completion-review consistency,
redirect follow-up, retained material questions, one counted reconsideration, and
longer explanations using offline tests before any separately authorized repetition.
The working default is $0.25. Reconsideration may cause budget-forced completion;
report it separately from voluntary stopping. No repeat paid trial is authorized
by this implementation update.
