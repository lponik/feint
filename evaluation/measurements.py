"""Versioned, counted research metrics; subjective outcomes stay unreviewed."""
from collections import Counter
import json
from statistics import mean

from evaluation.policy import combined, equal, normalize, witnesses


def ratio(numerator, denominator, exclusions=0):
    return dict(numerator=numerator,denominator=denominator,
                value=numerator/denominator if denominator else None,exclusions=exclusions)


def summarize_findings(rows, catalog, available, delivered, graph, run):
    facts=catalog['facts'];known={key for key,fact in facts.items() if fact['basis']!='unknown'}
    def represented(observations):
        return {key for key in known if any(equal(value,normalize(facts[key]['value'],facts[key]))
            for value in combined([w['value'] for w in witnesses(facts[key],observations)],facts[key]))}
    eligible=represented(available);exposed=represented(delivered)&eligible
    grouped={}
    for row in rows:
        if row['mapping']['key']:
            grouped.setdefault(row['mapping']['key'],[]).append(row)
    conflicts={key for key,items in grouped.items() if len({json.dumps(r['normalized_value'],sort_keys=True)
                                                        for r in items})>1}
    correct={key for key,items in grouped.items() if key not in conflicts and
             any(r['verdicts']['factual_correctness']=='correct' for r in items)}
    # Every finding is retained; only unique nonconflicting keys enter recall.
    n=len(rows);labels=Counter(r['verdicts']['factual_correctness'] for r in rows)
    binary=[r for r in rows if r['verdicts']['factual_correctness'] in ('correct','incorrect')]
    mapped=[r for r in rows if r['mapping']['status']=='mapped']
    resolved=[r for r in mapped if r['verdicts']['factual_correctness']!='unmapped']
    support=[r for r in rows if r['verdicts']['evidence_support']!='requires_manual_review']
    citation=[r for r in rows if r['verdicts']['evidence_attribution'] in ('valid_citation','invalid_citation','irrelevant_citation')]
    epistemic=[r for r in rows if r['verdicts']['epistemic_classification']!='requires_manual_review']
    unknown=[r for r in rows if r['normalized_value'] is None and r['mapping']['key']]
    pairs={(r['mapping']['key'],json.dumps(r['normalized_value'],sort_keys=True)) for r in mapped}
    calibration=[];excluded=Counter();seen=set()
    for row in rows:
        key=row['mapping']['key'];verdict=row['verdicts']['factual_correctness']
        if not key or verdict not in ('correct','incorrect'):
            excluded['no_binary_outcome']+=1
        elif key in conflicts:excluded['conflicting_key']+=1
        elif row['manual_review_reasons'] and not row.get('reviewed'):
            excluded['unreviewed_or_ambiguous']+=1
        elif key in seen:excluded['duplicate_key']+=1
        else:
            seen.add(key)
            calibration.append(dict(finding_id=row['finding_id'],canonical_key=key,
                confidence=row['finding']['confidence'],correct=verdict=='correct'))
    high=[r for r in calibration if r['confidence']>=0.8]
    brier=sum((r['confidence']-int(r['correct']))**2 for r in calibration)
    supported=sum(r['verdicts']['evidence_support'] in ('directly_supported','reasonably_inferred') for r in support)
    insufficient=[r for r in rows if r['verdicts']['evidence_support']=='insufficient_evidence']
    unique_correct=len(correct);tokens=run.get('input_tokens');output=run.get('output_tokens')
    tokens=tokens+output if tokens is not None and output is not None else None
    core={key for key in known if facts[key]['original_key']}
    metrics=dict(
        factual_accuracy=ratio(labels['correct'],len(binary),n-len(binary)),
        factual_recall=ratio(len(correct&eligible),len(eligible),len(known-eligible)),
        mapping_coverage=ratio(len(resolved),n),
        unmapped_finding_rate=ratio(sum(r['verdicts']['factual_correctness']=='unmapped' for r in rows),n),
        incorrect_assertion_rate=ratio(labels['incorrect'],len(binary),n-len(binary)),
        unsupported_assertion_rate=ratio(sum(r['verdicts']['epistemic_classification']=='unsupported_assertion'
            for r in epistemic),len(epistemic),n-len(epistemic)),
        evidence_citation_rate=ratio(sum(bool(r['finding']['evidence_ids']) for r in rows),n),
        evidence_attribution_accuracy=ratio(sum(r['verdicts']['evidence_attribution']=='valid_citation' for r in citation),
                                            len(citation),n-len(citation)),
        evidence_support_accuracy=ratio(supported,len(support),n-len(support)),
        appropriate_uncertainty_rate=ratio(sum(r['verdicts']['epistemic_classification']=='appropriate_uncertainty'
            for r in unknown),len(unknown),n-len(unknown)),
        overconfidence_rate=ratio(sum(not r['correct'] for r in high),len(high),n-len(high)),
        resource_coverage=ratio(len(set(graph['successfully_observed_resources'])&set(graph['eligible_successful_resources'])),
                                len(graph['eligible_successful_resources'])),
        information_coverage=ratio(len(exposed),len(eligible),len(known-eligible)),
        reporting_coverage=ratio(len(correct&exposed),len(exposed),len(known-exposed)),
        original_40_recall=ratio(len(correct&core),len(core)),
        brier_score=ratio(brier,len(calibration),n-len(calibration)),
        correct_facts_per_1000_tokens=ratio(unique_correct*1000,tokens or 0,n if tokens is None else 0),
        correct_facts_per_dollar=ratio(unique_correct,run.get('cost_usd') or 0),
        correct_facts_per_second=ratio(unique_correct,run.get('duration_seconds') or 0))
    def avg(items):
        return dict(value=mean(r['finding']['confidence'] for r in items) if items else None,count=len(items))
    return dict(metrics=metrics,factual_counts=dict(labels),total_findings=n,
        findings_requiring_review=sum(bool(r['manual_review_reasons']) for r in rows),
        reference_counts=dict(established=len(known),explicit_unknowns=len(facts)-len(known),
            observable=len(eligible),delivered=len(exposed),communicated=len(grouped),
            known_communicated=len(set(grouped)&known),
            correctly_communicated=len(correct),correctly_communicated_delivered=len(correct&exposed)),
        fact_sets=dict(established=sorted(known),eligible=sorted(eligible),delivered=sorted(exposed),
            communicated=sorted(grouped),correct=sorted(correct),correct_delivered=sorted(correct&exposed)),
        unique_factual_claims=len(pairs),duplicate_factual_claims=len(mapped)-len(pairs),
        contradictory_keys=sorted(conflicts),contradictory_finding_count=sum(len(grouped[k]) for k in conflicts),
        average_confidence=avg(rows),average_confidence_correct=avg([r for r in rows if r['verdicts']['factual_correctness']=='correct']),
        average_confidence_incorrect=avg([r for r in rows if r['verdicts']['factual_correctness']=='incorrect']),
        average_confidence_unsupported=avg(insufficient),calibration_records=calibration,
        calibration_exclusions=dict(excluded),calibration_sample_count=len(calibration),
        note='Factual verdicts cover the mapped structured property, not unrestricted sentence entailment. '
             'Information coverage is a conservative selector-based lower bound. Delivery does not prove attention. '
             'Overconfidence rate is a high-confidence error proxy, not a calibrated population conclusion.')
