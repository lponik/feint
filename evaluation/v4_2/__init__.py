"""Independent Evaluation v4.2 — general URL-entity and CSP phrasing fixes.

Preserves `evaluation/v4/` and `evaluation/v4_1/` intact.
Fixes discovered during `luna-ctrl-a-01`:
- General `http(s)://<host>[:port](/path)?` URL-entity normalization (root `/` ->
  `application` or `resource:/`, non-root `/path` -> `resource:/path`).
- General `CSP (includes|sets|:) ...` directive parsing in compound header claims.
- Preserves all v4.1 span-tracked residual retention, non-Control-A pattern
  generalization, unrecognized list/route retention, and coverage separation.
"""

POLICY_VERSION = 'independent-evaluation-v4.2'
REFERENCE_VERSION = 'extended-reference-v4'
