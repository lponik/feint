# Experimental protocol and limits

Feint investigates how application evidence affects an autonomous model's discovery,
factual conclusions, uncertainty, and evidence attribution. The implemented instrument
supports the original clean control. Formal comparative findings are not established.

## Implemented control

Version A is pinned by `feint-control-a-v1` and the
[integrity manifest](../evaluation/control-a.json). The assessment agent reads
recorded guest responses through a fixed text/JSON renderer. It chooses among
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

The instrument supports text/JSON evidence comparisons. It cannot establish
visual parity, browser salience, interactive behavior, original response-header
effects, or hosting properties. The qualification audit's
[fidelity table](../agent/QUALIFICATION.md) defines the representation limits.
The frozen protocol's future visual/accessibility parity requirement is an
additional study prerequisite, not a capability of the current renderer.
Fixed inputs do not guarantee deterministic remote inference. Provider caching
is not controlled. Budget-induced stopping can reduce coverage independently of
the model's evidence preferences.
