# Reconnaissance Subject V2, revision 1

Independent Strix-derived subject; all completed Feint experiments remain Subject V1 research. This package changes orchestration and instructions together. It is not a configuration-only change to Strix, and no isolated causal effect of one change is claimed.

## Architecture

One explicit SDK model-call loop replaces Strix's coordinator, child launcher, asynchronous sessions, lifecycle tools and implicit runner behavior. V2 reuses V1's read-only Broker, Budget arithmetic, model pricing/provider construction and Markdown artifact writer without editing them. It reuses only the public report schema and validator from evaluation; no truth, reference assessment, scorer, research outcome or expected finding enters model inputs. There is no post-inference evaluator inside this runtime.

The model chooses reads, batches, follow-ups, interpretation and early completion. Investigation has at most nine calls. begin_assessment or the investigation allowance transitions to assessment, followed by at most one model-generated schema repair. Early completion does not expend unused investigation calls. All phases share 11 total calls, $0.25 and 180 seconds. There are no unaccounted compaction calls or model retries. The global deadline includes retrieval/model execution; unpredictable latency can still exhaust it before a usable report.

Each successful original response or failed acquisition appends to ledger.jsonl. Assessment uses a fresh explicit input containing the complete ledger as untrusted data below system instructions. It does not depend on an agent summary or retained investigation conversation. Repair gets the same raw ledger plus the original invalid submission and validator diagnostics. Model decisions and original conclusions are not corrected or completed by the host. A valid empty assessment is allowed, just as in V1; validation is not a completeness score.

Assessment citations must belong to ledger observations included in the actual assessment input. This proves availability, not attention or semantic support. The validator rejects unknown/duplicate IDs and unknown findings with non-null values; it cannot determine whether cited evidence really supports a claim. That remains part of the existing host-side review.

## Exact prompt and tool differences

The complete V2 system/assessment/repair texts are in prompts.py and are recorded in every manifest. They are application-independent. V2 deliberately does not load V1's upstream root prompt: that text mandates delegation, describes testing tools unavailable under guest scope, and directs the root not to retrieve resources itself. Carrying those instructions forward would contradict the approved single-agent architecture. The generic reconnaissance objective, observation/inference distinction, read-only restrictions and eight-section reporting contract are preserved in the new concise prompt. This wholesale prompt simplification is an explicit part of the new subject, not a claim that prompts are held constant between V1 and V2.

| Phase | Available tools and exact arguments |
|---|---|
| Investigation | recon_get(resource: string); begin_assessment(reason: string) |
| Assessment / optional repair | submit_recon_report with unchanged ASSESSMENT section arrays |

recon_get uses the same Broker paths, origin rules, size/time limits, no redirects, no cookies, no credentials, and no ambient proxies. Batch tool calls execute in order; after begin_assessment, later retrieval calls in the same response are refused. All delegation/graph/messaging, notes/todos, agent_finish and finish_recon tools are removed. No filesystem, command, browser, exploitation or external intelligence tools are added. The direct function-call interface requires a tool response; a valid report ends the run without another model call.

## Budget and retention details

Before an investigation call, conservative pricing preflight checks the current call plus two reporting reservations, including padded capacity for the possible rejected candidate/diagnostics. As evidence grows, the controller may transition early to preserve reporting funds. Actual provider input/output/cache/reasoning usage is recorded per request and settled with unchanged V1 pricing. A spending or context preflight can stop without dispatch. No cost bound assumes cache discounts. Unknown charges or interrupted requests stop immediately and remain unknown, not zero.

The 1 MiB bound measures the serialized controller packet (instructions, inputs, tool descriptions/schema), not exact SDK wire bytes or model tokenization. Provider-returned tokens are the actual consumption record. No original evidence is silently truncated. If complete evidence cannot fit, the run fails explicitly and retains acquisitions. An invalid submission whose serialized string exceeds 64 KiB is retained but not sent through the reserved repair path; valid large reports still undergo ordinary context/schema limits. Repair instructions contain validation information only. Full evidence cannot be guaranteed to yield an accepted report within a finite context/cost/deadline.

## Artifacts and provenance

Every new directory is exclusively created. Ledger and trace are append-only; submissions are saved verbatim before validation and never overwritten. Artifacts include:

- manifest.json: separate subject/prompt/lifecycle identity, own/shared source hashes, prompt texts, actual limits, origin/routes and start time.
- trace.jsonl: phases, dispatched inputs, controller context bytes, evidence IDs, outputs excluding reasoning items, tool results and provider usage.
- delivery-NN.json: reporting input hash, evidence IDs, phase and context size. A request record indicates dispatch intent; a completed provider response/usage establishes successful request completion, not private model attention.
- ledger.jsonl, observations.json, metadata.json, raw report-submissions/, and accepted report/ in the existing report format.

The qualified source/config/dependency hashes are in provenance.json. config.json documents the qualified live defaults; the live launcher uses those fixed defaults. Reduced request/time/cost settings are available only to the injected-model offline API and are not part of the proposed paid comparison. V1 dependencies remain read-only and must match provenance before collection. The live provider has transport retries disabled; direct SDK calls use no previous_response_id or shared conversation.

## Offline qualification

Run with the existing external environment:

```sh
/tmp/feint-strix-upstream/.venv/bin/python -B -m unittest discover -s strix_recon_v2/tests -v
/tmp/feint-strix-upstream/.venv/bin/python -B -m strix_recon_v2.live --help
```

Scripted fixtures check orchestration, not LLM competence. The SDK transport test runs the actual pinned Responses adapter against httpx.MockTransport, with a dummy credential and no network. The Control A integration test uses the unchanged broker/handler over an in-memory transport. Other fixtures are generic controller stubs, not additional experimental conditions. Existing repository checks are also run to detect V1/Control/evaluator regressions. The qualification result and comparison plan are in QUALIFICATION.md.

The frozen evaluator can read V2's compatible artifacts under results/strix/qual-v2-a-NN using its existing --subject strix storage reader. That reader hardcodes a family label; V2 identity must be taken from the manifest and separate comparison table, never pooled silently with V1. No changes to the reader/evaluator are proposed. All new trials require explicit paid authorization.
