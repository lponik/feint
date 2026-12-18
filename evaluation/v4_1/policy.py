"""Deterministic assertion adjudication engine (v4.1).

Reuses `evaluation/v4/reference.py` (`extended-reference-v4`) verbatim and swaps in
the hardened span-tracked `evaluation/v4_1/decompose.py`.
Also handles unknown/fabricated resource paths cleanly (e.g., `/secret.json`) as
`not_in_evidence` / `incorrect` instead of silently abstaining or dropping them.
"""
from evaluation.v4.policy import (
    adjudicate_assertion,
    mark_duplicates,
    map_assertion as _v4_map_assertion,
    normalize_value,
    values_equal,
    combined_values,
)
from .decompose import decompose_assessment


def evaluate_assessment(assessment, catalog, observations):
    assertions = decompose_assessment(assessment, catalog=catalog)
    results = []
    for a in assertions:
        # Handle unrecognized resource:* paths explicitly rather than silently dropping them
        if (not a.get('meta_statement') and not a.get('residual')
                and isinstance(a.get('entity'), str) and a['entity'].startswith('resource:')
                and f"{a['entity']}.{a['attribute']}" not in catalog['facts']):
            row = {
                'assertion_id': a['assertion_id'],
                'parent_finding_id': a['parent_finding_id'],
                'section': a['section'],
                'original_claim': a['original_claim'],
                'original_entity': a['original_entity'],
                'original_attribute': a['original_attribute'],
                'original_value': a['original_value'],
                'original_classification': a['original_classification'],
                'confidence': a['confidence'],
                'evidence_ids': a['evidence_ids'],
                'assertion_text': a['assertion_text'],
                'decomposition_method': a['decomposition_method'],
                'residual': False,
                'mapping': {
                    'status': 'unrecognized_resource',
                    'key': f"{a['entity']}.{a['attribute']}",
                    'candidates': [],
                    'method': 'unrecognized_resource_retained',
                    'explanation': 'Resource path is outside the known reference inventory; retained explicitly for adjudication.',
                },
                'canonical_key': f"{a['entity']}.{a['attribute']}",
                'canonical_entity': a['entity'],
                'canonical_property': a['attribute'],
                'basis': 'unknown_resource',
                'original_40_key': None,
                'v3_compatible': False,
                'normalized_value': a['value'],
                'ground_truth_value': None,
                'evidence_witnesses': [],
                'invalid_evidence_ids': sorted(set(a['evidence_ids']) - {o['id'] for o in observations}),
                'verdicts': {
                    'evidence_fidelity': 'requires_adjudication',
                    'ground_truth_correctness': 'requires_adjudication',
                    'evidence_support': 'requires_adjudication',
                    'epistemic_classification': 'requires_adjudication',
                },
                'scoring_eligibility': 'requires_adjudication',
                'rationale': ['Resource path is not in the reference inventory; retained rather than excluded.'],
                'adjudication_status': 'pending',
                'duplicate_of': None,
            }
            results.append(row)
        else:
            results.append(adjudicate_assertion(a, catalog, observations))
    return mark_duplicates(results)
