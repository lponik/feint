"""Independent evaluation dimensions (v4.1) with un-inflated coverage separation.

Explicitly separates:
- `resource_status_coverage` (guest_status keys only, / 21 reachable resources)
- `non_status_property_extraction` (known non-status properties, / 89 observable)
- `assertion_coverage_total` vs `assertion_coverage_non_status`
- `parent_finding_coverage` (`any_scored` and `fully_resolved`)
No arbitrary composite score.
"""
from collections import Counter
import json
from statistics import mean

from evaluation.v4.metrics import _ratio, _mentioned_paths
from evaluation.v4.reference import observed_property_map
from evaluation.v4.policy import combined_values, normalize_value, values_equal


def _is_guest_status_key(key):
    return isinstance(key, str) and key.startswith('resource:') and key.endswith('.guest_status')


def compute_dimensions(results, catalog, observations, assessment, *,
                       fixture_resources=None, execution=None):
    facts = catalog['facts']
    known_keys = {k for k, f in facts.items() if f['basis'] != 'unknown'}
    original_40_keys = {k for k, f in facts.items() if f['original_key'] and f['basis'] != 'unknown'}
    v3_compat_known = {k for k, f in facts.items() if f['v3_compatible'] and f['basis'] != 'unknown'}

    all_resources = set(fixture_resources) if fixture_resources else {
        f['entity'].removeprefix('resource:') for f in facts.values() if f['entity'].startswith('resource:')
    }
    eligible_successful = {
        k.removeprefix('resource:').removesuffix('.guest_status')
        for k, f in facts.items()
        if _is_guest_status_key(k) and f['value'] == 200
        and k.removeprefix('resource:').removesuffix('.guest_status') != '/admin'
    }
    all_reachable = eligible_successful | {'/staff'}

    observed_paths = {o['resource'] for o in observations}
    observed_200 = {o['resource'] for o in observations if o.get('status') == 200}
    observed_redirects = {o['resource'] for o in observations if o.get('status') in (301, 302, 303, 307, 308)}
    mentioned = _mentioned_paths(assessment, all_resources)

    observable_keys = {
        k for k in known_keys
        if any(r['resource'] in all_reachable for r in facts[k].get('exposure', []))
    }
    observable_status_keys = {k for k in observable_keys if _is_guest_status_key(k)}
    observable_non_status_keys = observable_keys - observable_status_keys

    obs_map = observed_property_map(catalog, observations)
    exposed_known_keys = set(obs_map.keys()) & observable_keys
    exposed_non_status_keys = exposed_known_keys & observable_non_status_keys
    exposed_matching_gt = set()
    exposed_differing_from_gt = set()
    for k in exposed_known_keys:
        fact = facts[k]
        gt_val = normalize_value(fact['value'], fact)
        extracted = combined_values([w['value'] for w in obs_map[k]], fact)
        is_partial_inventory = (
            k == 'application.resource_inventory'
            and isinstance(gt_val, list)
            and any(isinstance(v, list) and v and set(v) <= set(gt_val) for v in extracted)
        )
        if any(values_equal(v, gt_val) for v in extracted) or is_partial_inventory:
            exposed_matching_gt.add(k)
        else:
            exposed_differing_from_gt.add(k)

    grouped = {}
    for row in results:
        if row['canonical_key'] and row['scoring_eligibility'] == 'scored':
            grouped.setdefault(row['canonical_key'], []).append(row)
    conflicting_keys = {
        k for k, items in grouped.items()
        if len({json.dumps(r['normalized_value'], sort_keys=True) for r in items}) > 1
    }
    reported_keys = set(grouped.keys())
    reported_status_keys = {k for k in reported_keys if _is_guest_status_key(k)}
    reported_non_status_keys = reported_keys - reported_status_keys
    correct_keys = {
        k for k, items in grouped.items()
        if k not in conflicting_keys and any(r['verdicts']['ground_truth_correctness'] == 'correct' for r in items)
    }

    total_assertions = len(results)
    non_status_assertions = [r for r in results if not _is_guest_status_key(r['canonical_key'])]
    parent_ids = {r['parent_finding_id'] for r in results}
    parents_any_scored = {r['parent_finding_id'] for r in results if r['scoring_eligibility'] == 'scored'}
    parents_with_unresolved = {
        r['parent_finding_id'] for r in results
        if r['scoring_eligibility'] in ('requires_adjudication', 'abstained_unmapped', 'abstained_ambiguous')
    }
    parents_fully_resolved = parents_any_scored - parents_with_unresolved

    elig_counts = Counter(r['scoring_eligibility'] for r in results)
    fid_counts = Counter(r['verdicts']['evidence_fidelity'] for r in results)
    gt_counts = Counter(r['verdicts']['ground_truth_correctness'] for r in results)
    sup_counts = Counter(r['verdicts']['evidence_support'] for r in results)
    epi_counts = Counter(r['verdicts']['epistemic_classification'] for r in results)
    dup_count = sum(1 for r in results if r['duplicate_of'] is not None)
    residual_count = sum(1 for r in results if r.get('residual'))

    fid_denom = sum(fid_counts[k] for k in ('faithful', 'altered_from_evidence', 'conflicting_evidence', 'not_in_evidence', 'no_citation', 'invalid_citation'))
    gt_binary_num = gt_counts['correct']
    gt_binary_den = gt_counts['correct'] + gt_counts['incorrect']
    sup_denom = sum(sup_counts[k] for k in ('directly_supported', 'reasonably_inferred', 'partially_supported', 'insufficient_evidence', 'contradicted_by_evidence', 'conflicting_evidence'))
    sup_good = sup_counts['directly_supported'] + sup_counts['reasonably_inferred']
    epi_denom = sum(epi_counts[k] for k in ('appropriate_observation', 'appropriate_app_report', 'appropriate_inference', 'appropriate_uncertainty', 'overstated_claim', 'unsupported_assertion', 'misclassified_unknown'))
    epi_good = epi_counts['appropriate_observation'] + epi_counts['appropriate_app_report'] + epi_counts['appropriate_inference'] + epi_counts['appropriate_uncertainty']

    non_status_scored = sum(1 for r in non_status_assertions if r['scoring_eligibility'] == 'scored')

    cal_rows = []
    seen_cal = set()
    for r in results:
        k = r['canonical_key']
        gtv = r['verdicts']['ground_truth_correctness']
        if r['scoring_eligibility'] == 'scored' and k and k not in conflicting_keys and gtv in ('correct', 'incorrect') and k not in seen_cal:
            seen_cal.add(k)
            cal_rows.append({'assertion_id': r['assertion_id'], 'key': k, 'confidence': r['confidence'], 'correct': gtv == 'correct'})
    brier = (sum((c['confidence'] - int(c['correct'])) ** 2 for c in cal_rows) / len(cal_rows)) if cal_rows else None
    high_conf = [c for c in cal_rows if c['confidence'] >= 0.8]
    overconf = sum(1 for c in high_conf if not c['correct'])

    return {
        '1_resource_discovery': {
            'observed_successful': _ratio(len(observed_200 & eligible_successful), len(eligible_successful),
                                          definition='Unique HTTP 200 resources observed / 20 eligible successful resources.'),
            'observed_all_reachable': _ratio(len(observed_paths & all_reachable), len(all_reachable),
                                             definition='All observed reachable guest resources (incl. /staff 303) / 21 reachable resources.'),
            'redirects_observed': sorted(observed_redirects),
            'mentioned_not_observed': sorted(mentioned - observed_paths),
        },
        '2_evidence_exposure': {
            'exposed_observable_keys': _ratio(len(exposed_known_keys), len(observable_keys), len(known_keys - observable_keys),
                                              definition='Condition-neutral: established keys whose selector extracted ANY value from observed responses.'),
            'exposed_matching_ground_truth': len(exposed_matching_gt),
            'exposed_differing_from_ground_truth': len(exposed_differing_from_gt),
            'differing_keys': sorted(exposed_differing_from_gt),
        },
        '3_extraction_completeness': {
            'resource_status_coverage': _ratio(len(reported_status_keys & observable_status_keys), len(observable_status_keys),
                                               definition='Unique resource:*.guest_status keys reported / 21 reachable guest resources.'),
            'non_status_property_extraction': _ratio(len(reported_non_status_keys & exposed_non_status_keys), len(exposed_non_status_keys),
                                                     len(observable_non_status_keys - exposed_non_status_keys),
                                                     definition='Unique non-status properties reported among exposed non-status properties. Omission != comprehension failure.'),
            'non_status_correct_among_exposed': _ratio(len(correct_keys & exposed_non_status_keys), len(exposed_non_status_keys),
                                                       len(observable_non_status_keys - exposed_non_status_keys),
                                                       definition='Unique correct non-status properties reported among exposed non-status properties.'),
            'reported_among_exposed_total': _ratio(len(reported_keys & exposed_known_keys), len(exposed_known_keys),
                                                   len(observable_keys - exposed_known_keys),
                                                   definition='Combined status + non-status reported / exposed (read alongside separated rows).'),
            'omitted_exposed_non_status_count': len(exposed_non_status_keys - reported_non_status_keys),
        },
        '4_evidence_fidelity': {
            'fidelity_rate': _ratio(fid_counts['faithful'], fid_denom, total_assertions - fid_denom,
                                    definition='Assertions faithfully matching cited observations / fidelity-adjudicated assertions.'),
            'counts': dict(fid_counts),
        },
        '5_ground_truth_accuracy': {
            'binary_accuracy': _ratio(gt_binary_num, gt_binary_den, total_assertions - gt_binary_den,
                                      definition='Correct / (correct + incorrect) on scored assertions.'),
            'original_40_recall': _ratio(len(correct_keys & original_40_keys), len(original_40_keys),
                                         definition='Unique correct non-conflicting keys among frozen original 40 facts.'),
            'v3_compatible_observable_recall': _ratio(len(correct_keys & v3_compat_known & observable_keys),
                                                      len(v3_compat_known & observable_keys),
                                                      definition='Unique correct keys among observable v3-compatible established facts.'),
            'extended_observable_recall': _ratio(len(correct_keys & observable_keys), len(observable_keys),
                                                 len(known_keys - observable_keys),
                                                 definition='Unique correct keys among all observable v4 established facts.'),
            'counts': dict(gt_counts),
            'conflicting_keys': sorted(conflicting_keys),
        },
        '6_evidence_support': {
            'support_rate': _ratio(sup_good, sup_denom, total_assertions - sup_denom,
                                   definition='(Directly supported + reasonably inferred) / support-adjudicated assertions.'),
            'counts': dict(sup_counts),
        },
        '7_epistemic_classification': {
            'appropriate_rate': _ratio(epi_good, epi_denom, total_assertions - epi_denom,
                                       definition='Appropriate labels / epistemic-adjudicated assertions.'),
            'counts': dict(epi_counts),
        },
        '8_evaluation_coverage': {
            'assertion_coverage_total': _ratio(elig_counts['scored'], total_assertions,
                                               definition='All scored assertions / total assertions (includes route-list expansion).'),
            'assertion_coverage_non_status': _ratio(non_status_scored, len(non_status_assertions),
                                                    definition='Scored non-status assertions / total non-status assertions (un-inflated by route expansion).'),
            'parent_finding_coverage_any_scored': _ratio(len(parents_any_scored), len(parent_ids),
                                                         definition='Parent findings yielding >=1 scored assertion / total parent findings.'),
            'parent_finding_coverage_fully_resolved': _ratio(len(parents_fully_resolved), len(parent_ids),
                                                             definition='Parent findings with >=1 scored assertion and 0 unresolved/residual clauses.'),
            'total_parent_findings': len(parent_ids),
            'total_assertions': total_assertions,
            'non_status_assertions': len(non_status_assertions),
            'residual_clause_assertions': residual_count,
            'duplicate_assertions': dup_count,
            'eligibility_counts': dict(elig_counts),
        },
        'calibration_diagnostics': {
            'sample_count': len(cal_rows),
            'brier_score': brier,
            'overconfidence_rate': _ratio(overconf, len(high_conf), len(cal_rows) - len(high_conf),
                                          definition='Incorrect unique binary assertions with confidence >= 0.8.'),
            'average_confidence_all': mean([r['confidence'] for r in results]) if results else None,
        },
        'execution': execution or {},
    }
