# Architectural decisions

This record describes current decisions and their trade-offs. It does not assign
unverified dates or invent measured outcomes. The abandoned-integration rationale
comes from supplied project context. Current mechanisms are verifiable in source.

| Decision | Context and rationale | Consequences and trade-offs |
|---|---|---|
| Use a synthetic enterprise application | Feint needs controlled evidence for studying assessment behavior. Meridian provides a fixed operations snapshot. | Fixtures and ground truth are inspectable and repeatable. External validity is limited to synthetic evidence. |
| Separate the subject and evaluator | An independent reference is required to interpret conclusions without coaching the subject. | Ground truth is loaded after inference. Free-form findings need a host naming adapter and manual review. |
| Discontinue PentestGPT | Supplied project history identifies dependency availability and architectural limitations in the original external-subject approach. | Its integration is abandoned. Historical results remain separate. No further failure details or comparative performance are established. |
| Use one lightweight model loop | The current controller makes observation choices and final assessment through one provider model with generic structured outputs. | The standard library is sufficient. Results characterize this particular controller and representation. |
| Preserve experimental blindness | Instructions and context should not cue the hypothesis or expected facts. | Research docs, inventories, scoring keys, and feedback stay host-only. Evidence naturally contains application facts. |
| Freeze Version A | Comparisons need a stable clean application and independently transcribed reference. | Existing hashes and tag remain unchanged. Fixes to frozen content require an explicit research decision rather than silent baseline replacement. |
| Use offline recorded observations | A finite environment provides isolated actions and deterministic evidence without live browser or shell behavior. | Rendering loses DOM, visual, header, and interaction information. Retrieval cannot repeat, and live penetration testing is outside scope. |
| Separate coverage and accuracy | Reading a resource does not imply reporting its facts correctly. | Both measures are reported. Neither establishes attention, citation entailment, or security validity. |
| Enforce execution budgets | Repetitions need bounded requests, estimated spend, and duration. | Final-cost reservations reduce discovery when needed. Failures can still prevent assessment and leave uncertain charges. |
| Use a compact documentation hierarchy | The repository has three implementation components and shared research constraints. | Four instruction files route to six specialized documents and existing operational guides. Add files only for a distinct unmet need. |
| Reanalyze free-form claims outside the frozen agent | The first baseline trial's 24 findings all missed v1 scoring keys, including explicit synonyms for known facts. | A versioned host-only policy wraps the original evaluator and writes separate reports. Original trials and agent v1 remain intact. Rules are post-hoc, conservative, and require independent review before confirmatory use. |
| Use one unified response representation | Flattening removed attributes, hierarchy, scripts, comments, and HTTP metadata. | The current environment supplies the recorded body once with ordered headers. One model and history remain. Increased input size can cause budget completion earlier. Historical v1 stays in Git and is not pooled with this revision. |
| Evaluate truth and evidence independently | Narrow naming-based scoring missed observable facts, while correct facts can still lack cited support. | V3 uses independently sourced, versioned references, deterministic selectors and counted metrics. Ambiguous findings remain auditable manual cases. The pilot informs policy development but is never promoted into a formal baseline. |

Implementation details are in [architecture.md](architecture.md),
[runtime.md](../agent/docs/runtime.md), and
[metrics.md](../evaluation/docs/metrics.md). Study constraints are in the
[experiment protocol](experiment-protocol.md).

For a new consequential decision, add its context, decision, rationale, and
trade-offs here. Record whether it is implemented or planned. Link to evidence or
the relevant code. Do not turn routine implementation changes into decision records.
