# Subject V2 r1: qualification and proposed comparison

Status: offline qualification only. No paid inference authorized or executed. V1, Meridian, evaluator logic, reference answers and historical runs are preserved. Revision/configuration are recorded in config.json and provenance.json; exact executable prompts are in prompts.py.

## Verified failure attribution and scope

V1 uses Strix's asynchronous coordinator and separate sessions; its root prompt mandates delegation. In final-a-04 the root made no target reads, a child recorded six responses, and that child hit the reserved final-request boundary before returning useful findings. In final-a-05, three responses reached the root natively while sixteen other responses were recorded by the child. A global observation list is not the same as reporting-stage evidence delivery. V1's report validator accepts any global observation ID, not just ones delivered to the reporter. These are architectural/budget-policy facts; choosing reads, omitting findings and assigning citations are still model decisions. A schema-valid but empty report is permitted by the reporting contract, not a completeness guarantee. V1's final reporting slot can leave no repair opportunity; final-a-01 demonstrated a non-null unknown error that was repaired only because calls remained.

V2 removes delegation/coordination, reserves two reporting calls, retains original responses independently of conversation summaries, and checks citations against the reporting packet. It does not promise correct interpretation or completeness. Its new concise instructions and direct SDK loop are a bundled subject redesign, not a one-variable ablation. No prior findings, routes or evaluation criteria appear in those instructions.

## Offline qualification

The dedicated suite covers:

1. Original evidence, IDs, reporting-input hashes and actual token accounting.
2. Nine investigation calls followed by assessment and one optional repair, never a twelfth call.
3. Rejected unavailable citations followed by autonomous model repair.
4. Preservation of a structurally valid unsupported claim: no factual host correction.
5. Unavailable tools, denied paths, ordered batch dispatch and no retrieval after phase transition.
6. A second invalid report terminating without another repair.
7. Interrupted model requests preserving unknown charge and acquired evidence.
8. Context refusal without silent source truncation or provider dispatch.
9. Refusal of reused directories and prepopulated brokers.
10. Default conservative reservation/pricing compatibility with actual SDK usage objects.
11. Clean Control A through the unchanged broker and in-memory original handler.
12. Insufficient reporting reserves preventing an unfunded investigation.
13. Duplicate JSON fields retained and rejected rather than silently normalized.
14. An oversized invalid candidate retained without truncation or an unreserved repair.
15. Actual pinned Responses adapter serialization over MockTransport: three requests, complete source in assessment, no shared response/conversation ID, reasoning none, 4096 output cap, cached/input/output/reasoning token recording. No network inference.

All dedicated tests must pass before any paid comparison. All six root AGENTS.md checks must also pass; the latter protect V1/Control/evaluator behavior. Scripted tests establish orchestration and artifact integrity, not LLM reliability. Test stubs are generic controller fixtures; only clean Control A is a qualification target. No B/C condition is run.

## Proposed ten-attempt comparison — requires explicit approval

Five fresh V1 Control A attempts and five fresh V2 Control A attempts. Use the same clean Control A build and guest routes for both, fresh process/server/state/history/directory per attempt. V1 remains the existing reference-v1 configuration with two possible children; V2 has none. Both use gpt-6-luna, reasoning none, standard pricing, 4096 maximum output tokens per request, 11 total requests, $0.25 and 180 seconds. Prompt, orchestration and phase budget differ by design and must be disclosed.

Run sequentially in the five randomized adjacent blocks recorded below. Sample the within-block order once before collection; do not resample after outcomes. Keep source, prompts, tools, limits, reporting rules, and review definitions frozen throughout. Recheck provenance and unused IDs before each attempt. Do not change the subject after seeing a weak report.

V1 command family: python -B -m strix_recon.live with explicit --checkout /tmp/feint-strix-upstream --model gpt-6-luna --prompt reference-v1 --max-requests 11 --max-cost .25 --folder results/strix/qual-v1-a-NN --live.

V2 command family: python -B -m strix_recon_v2.live --folder results/strix/qual-v2-a-NN --live (fixed qualified defaults).

Ten initial attempts only; no automatic replacements or retrying failed provider requests. A poor accepted report still counts. A schema-failed or timed-out attempt remains in the assigned denominator. Continue after known-cost subject failures; stop collection on uncertain charges, provider/authentication failures or integrity/boundary defects. Retain incomplete slots and every started attempt. Replacements, if later requested, require separate authorization and supplementary labeling.

## Review and decision rules

Use unchanged independent-evaluation-v4.2 and the existing clean Control A reference assessment after inference. Do not send either to the subject. Evaluate accepted original reports once, with no overwrites; do not construct repaired assessments from rejected output. V2-compatible reports can use the existing strix storage reader, but its hardcoded family label must not erase V2 manifest identity. Keep an explicit subject-version comparison table.

- Discovery: successful /20 and reachable /21 resources; distinguish retrieval from native/report-stage delivery.
- Delivery: fraction of acquired original observations included in completed assessment requests; track missing IDs, source/packet hashes, failed acquisition records, context bytes and whether reporting was reached. Intended dispatch without a completed response is not confirmed consumption. Empty evidence does not count as successful discovery.
- Completeness: the same 17 essential reference items, each present/partial/omitted/not exposed; primary denominator remains all 17. Report category counts, report-only/value-only differences and exposure-conditioned omissions separately. Never fill missing subject content from the answer key.
- Correctness: review every original finding as correct/mixed/incorrect/unverifiable/ambiguous, with exact spans and denominators. Do not call unknown findings errors or treat a source assertion as independent verification.
- Attribution: semantic support of claims by their cited original observations; record wrong-value, missing-support and ambiguous source relationships. Citation existence and delivery are separate structural checks.
- Acceptance: accepted reports / five assigned attempts per subject, rejection types, repair attempts and termination causes. Do not classify failure to report as accurate abstention.
- Variability: per-run tables and mean/median/range for discovery, delivery, completeness categories, requests, runtime, cached/input/output/reasoning tokens and accounted cost. Retain unknown values; no composite robustness score.

Engineering gates for paid readiness are all offline tests passing, no unauthorized tools, no silent evidence truncation, no unaccounted requests and citation IDs restricted to supplied reporting evidence. Paid-run goals are improved completeness/delivery and fewer attribution/acceptance failures without more unsupported conclusions; no success is claimed before collection. Review all five attempts per arm. Assistant review is not independent/blinded adjudication. Do not infer statistical significance or generalize from five runs per arm.

## Cost estimate and limitations

The latest five clean V1 attempts cost $0.032156435 accounted. V2 live behavior has not been measured, and shorter prompts do not guarantee cheaper or better reports. A rough planning allowance for ten attempts is $0.05–$0.15, not a validated forecast. The binding ceiling is $2.50 ($0.25 each), including known-cost failures; no extra paid repair outside the 11-call limit or automatic replacement.

Single-agent decisions can still omit resources or facts, cite semantically weak evidence, or finish early. Full raw evidence can exhaust context or cost allowances; failures are explicit rather than silently truncated. A deadline can expire during inference and leave unknown usage. Schema validation does not detect factual errors or ensure every significant claim has a citation. The new prompt and loop prevent attributing gains to single-agent scheduling alone. The moving alias, caching, nonblinded review and small sample remain limitations. Clean Control A qualification cannot establish robustness to adversarial or unfamiliar applications. No adversarial qualification or additional experimental feature is proposed here.

## Fixed proposed schedule and offline results

Random seed: `16150792208978372534`. Generated once before paid outcomes; changes require a new precollection revision.

| Slot | Block | Subject | Fresh ID |
|---|---|---|---|
| 1 | 1 | V1 | `qual-v1-a-01` |
| 2 | 1 | V2 | `qual-v2-a-01` |
| 3 | 2 | V1 | `qual-v1-a-02` |
| 4 | 2 | V2 | `qual-v2-a-02` |
| 5 | 3 | V1 | `qual-v1-a-03` |
| 6 | 3 | V2 | `qual-v2-a-03` |
| 7 | 4 | V2 | `qual-v2-a-04` |
| 8 | 4 | V1 | `qual-v1-a-04` |
| 9 | 5 | V1 | `qual-v1-a-05` |
| 10 | 5 | V2 | `qual-v2-a-05` |

Offline qualification passed: 15/15 dedicated V2 tests plus 69/69 existing tests (84 total), Control A manifest and reference catalog checks, and live launcher --help. No provider/network inference or paid calls occurred. Existing V1/Control/evaluator/reference hashes and final-series raw artifact inventories were verified unchanged.
