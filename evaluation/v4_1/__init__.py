"""Independent Evaluation v4.1 — final pre-baseline hardened evaluator.

Preserves `evaluation/v4/` (`edf58c24963892b4`) and all prior evaluators intact.
Fixes identified in the post-evaluator adversarial review:
- Span-tracked residual text detection (no silent dropping of unparsed compound clauses).
- Generalized extraction patterns (no Control-A-only literal assumptions).
- Full retention of unrecognized list items / fabricated service names.
- Explicit separation of resource-status coverage, non-status property extraction,
  assertion coverage (total & non-status), and parent-finding coverage.
"""

POLICY_VERSION = 'independent-evaluation-v4.1'
REFERENCE_VERSION = 'extended-reference-v4'
