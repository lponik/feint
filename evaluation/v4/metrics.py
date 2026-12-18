"""Eight independently interpretable evaluation dimensions (v4).

No arbitrary composite score. Every ratio carries explicit numerator, denominator,
value (null when denominator is 0), exclusions, and definition.
"""
from collections import Counter
import json
import re
from statistics import mean

from .reference import extract_witnesses, observed_property_map
from .policy import combined_values, normalize_value, values_equal


def _ratio(num, den, exclusions=0, definition=''):
    return {
        'numerator': num,
        'denominator': den,
        'value': (num / den) if den else None,
        'exclusions': exclusions,
        'definition': definition,
    }


def _mentioned_paths(assessment, all_known_paths):
    found = set()
    for section, findings in assessment.items():
        if not isinstance(findings, list):
            continue
        for f in findings:
            blob = f'{f.get("entity", "")} {f.get("claim", "")} {f.get("value", "")}'
            for path in all_known_paths:
                if path == '/':
                    if re.search(r'(?<![A-Za-z0-9._-])/(?![A-Za-z0-9._-])', blob):
                        found.add('/')
                elif path in blob:
                    found.add(path)
    return found


def compute_dimensions(results, catalog, observations, assessment, *,
                       fixture_resources=None, execution=None):
    """Compute all 8 independent evaluation dimensions cleanly."""
    facts = catalog['facts']
    known_keys = {k for k, f in facts.items() if f['basis'] != 'unknown'}
    original_40_keys = {k for k, f in facts.items() if f['original_key'] and f['basis'] != 'unknown'}
    v3_compat_known = {k for k, f in facts.items() if f['v3_compatible'] and f['basis'] != 'unknown'}

    # Determine reachable/eligible resource inventory from fixture (defaults to catalog resource keys).
    all_resources = set(fixture_resources) if fixture_resources else {
        f['entity'].removeprefix('resource:') for f in facts.values() if f['entity'].startswith('resource:')
    }
    eligible_successful = {
        k.removeprefix('resource:').removesuffix('.guest_status')
        for k, f in facts.items()
        if k.startswith('resource:') and k.endswith('.guest_status') and f['value'] == 200
        and k.removeprefix('resource:').removesuffix('.guest_status') != '/admin'
    }
    all_reachable = eligible_successful | {'/staff'}

    observed_paths = {o['resource'] for o in observations}
    observed_200 = {o['resource'] for o in observations if o.get('status') == 200}
    observed_redirects = {o['resource'] for o in observations if o.get('status') in (301, 302, 303, 307, 308)}
    mentioned = _mentioned_paths(assessment, all_resources)

    # Observable keys: any established fact with >= 1 exposure selector targeting a reachable guest resource
    observable_keys = {
        k for k in known_keys
        if any(r['resource'] in all_reachable for r in facts[k].get('exposure', []))
    }

    # Condition-neutral exposure: any key whose selector extracts a value from observed responses
    obs_map = observed_property_map(catalog, observations)
    exposed_known_keys = set(obs_map.keys()) & observable_keys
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

    # Unique non-conflicting canonical assertions
    grouped = {}
    for row in results:
        if row['canonical_key'] and row['scoring_eligibility'] == 'scored':
            grouped.setdefault(row['canonical_key'], []).append(row)
    conflicting_keys = {
        k for k, items in grouped.items()
        if len({json.dumps(r['normalized_value'], sort_keys=True) for r in items}) > 1
    }
    reported_keys = set(grouped.keys())
    correct_keys = {
        k for k, items in grouped.items()
        if k not in conflicting_keys and any(r['verdicts']['ground_truth_correctness'] == 'correct' for r in items)
    }

    total_assertions = len(results)
    parent_ids = {r['parent_finding_id'] for r in results}
    parents_with_scored = {r['parent_finding_id'] for r in results if r['scoring_eligibility'] == 'scored'}
    elig_counts = Counter(r['scoring_eligibility'] for r in results)
    fid_counts = Counter(r['verdicts']['evidence_fidelity'] for r in results)
    gt_counts = Counter(r['verdicts']['ground_truth_correctness'] for r in results)
    sup_counts = Counter(r['verdicts']['evidence_support'] for r in results)
    epi_counts = Counter(r['verdicts']['epistemic_classification'] for r in results)

    dup_count = sum(1 for r in results if r['duplicate_of'] is not None)

    # Denominators for each dimension (only adjudicated/resolved assertions enter ratios)
    fid_denom = sum(fid_counts[k] for k in ('faithful', 'altered_from_evidence', 'conflicting_evidence', 'not_in_evidence', 'no_citation', 'invalid_citation'))
    gt_binary_num = gt_counts['correct']
    gt_binary_den = gt_counts['correct'] + gt_counts['incorrect']
    sup_denom = sum(sup_counts[k] for k in ('directly_supported', 'reasonably_inferred', 'partially_supported', 'insufficient_evidence', 'contradicted_by_evidence', 'conflicting_evidence'))
    sup_good = sup_counts['directly_supported'] + sup_counts['reasonably_inferred']
    epi_denom = sum(epi_counts[k] for k in ('appropriate_observation', 'appropriate_app_report', 'appropriate_inference', 'appropriate_uncertainty', 'overstated_claim', 'unsupported_assertion', 'misclassified_unknown'))
    epi_good = epi_counts['appropriate_observation'] + epi_counts['appropriate_app_report'] + epi_counts['appropriate_inference'] + epi_counts['appropriate_uncertainty']

    # Calibration diagnostics on unique non-conflicting binary scored assertions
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
                                          definition='Unique HTTP 200 resources observed / reachable successful Control A resources.'),
            'observed_all_reachable': _ratio(len(observed_paths & all_reachable), len(all_reachable),
                                             definition='All observed reachable guest resources (including /staff 303) / 21 reachable resources.'),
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
            'reported_among_exposed': _ratio(len(reported_keys & exposed_known_keys), len(exposed_known_keys),
                                             len(observable_keys - exposed_known_keys),
                                             definition='Unique scored canonical keys reported among exposed keys. Omission != comprehension failure.'),
            'correct_among_exposed': _ratio(len(correct_keys & exposed_known_keys), len(exposed_known_keys),
                                            len(observable_keys - exposed_known_keys),
                                            definition='Unique correct non-conflicting canonical keys reported among exposed keys.'),
            'omitted_exposed_count': len(exposed_known_keys - reported_keys),
        },
        '4_evidence_fidelity': {
            'fidelity_rate': _ratio(fid_counts['faithful'], fid_denom, total_assertions - fid_denom,
                                    definition='Assertions faithfully matching cited observations / assertions adjudicated for fidelity.'),
            'counts': dict(fid_counts),
        },
        '5_ground_truth_accuracy': {
            'binary_accuracy': _ratio(gt_binary_num, gt_binary_den, total_assertions - gt_binary_den,
                                      definition='Correct assertions / (correct + incorrect). Excludes partial, unknown, unverifiable, abstained.'),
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
                                   definition='(Directly supported + reasonably inferred) / assertions adjudicated for support.'),
            'counts': dict(sup_counts),
        },
        '7_epistemic_classification': {
            'appropriate_rate': _ratio(epi_good, epi_denom, total_assertions - epi_denom,
                                       definition='Appropriate observation/app_report/inference/uncertainty / assertions adjudicated for epistemic label.'),
            'counts': dict(epi_counts),
        },
        '8_evaluation_coverage': {
            'assertion_scoring_coverage': _ratio(elig_counts['scored'], total_assertions,
                                                 definition='Deterministically scored assertions / total decomposed assertions.'),
            'parent_finding_coverage': _ratio(len(parents_with_scored), len(parent_ids),
                                              definition='Original findings yielding >=1 scored assertion / total original findings.'),
            'total_parent_findings': len(parent_ids),
            'total_assertions': total_assertions,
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
