# Commit readiness audit — 19 December 2026

The current offline suites pass. The README now describes the current research subject, interleaved cohort, results with separate denominators, and limitations. This audit does not certify general security or scientific reproducibility.

## Verified

- Frozen Control A: 19 generated resources and five reference files match. Extended reference catalog check passes.
- 72 offline tests pass: Meridian 12, evaluation 4 + 10, shared Strix primitives 6, V2 15, reporting 22, launcher 3.
- Interleaved dry run passes the in-memory Normal/Trapped route smoke check without model calls.
- `git diff --check` passes.
- No tracked `.env` or `.aws/` files. A common credential-pattern scan of tracked and untracked non-ignored files found no matching paths; this is a heuristic, not a full secret-history audit.
- Private study artifacts remain ignored. No paid inference was executed and no historical results were changed.

## Findings to review before publication

- **Large existing cleanup:** the incoming working tree removes the archive, earlier experimental conditions, V1 runtime, and prompt reference files (including their license/attribution). These deletions were preserved, not independently approved or reconstructed by this audit. Review their scope and upstream attribution obligations before committing the whole tree.
- **Historical documentation drift:** old architecture/protocol records and component AGENTS files still reference retired paths. The active documentation index and Meridian guide now distinguish current entry points. Historical records were not rewritten to imply the old experiments used V2.
- **Reproduction environment:** V2 qualification records dependencies, but current test instructions rely on `/tmp/feint-strix-upstream/.venv`; a fresh-clone dependency bootstrap remains missing. Provenance refers to the original qualification snapshot and removed V1 files. It must not be silently regenerated as though this cleanup were the qualified snapshot.
- **Private evidence:** headline results can be checked locally against `results/study/interleaved-n10-metrics.json`, but those artifacts will not accompany a public clone. The website writeup should provide the supporting methods and evidence intended for publication.
- **Scope of this audit:** offline functional checks, working-tree hygiene, and documentation review. No visual parity capture, live model run, full Git-history secret scan, or comprehensive security review was performed.

No commit or push was made. Review the existing deletion scope and provenance/attribution limitations before publishing this combined change.
