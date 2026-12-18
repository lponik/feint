"""Offline review packet: python3 -B -m evaluation.review RUN_ID."""
import argparse
from copy import deepcopy
from datetime import datetime
import json

from evaluation.catalog import load
from evaluation.evaluate_run import digest, encoded, evaluate_run, read_run, write_json
from evaluation.policy import normalize, equal

LABELS={
    'factual_correctness':{'correct','incorrect','partially_correct','unknown','unverifiable','unmapped'},
    'evidence_attribution':{'valid_citation','invalid_citation','missing_citation','irrelevant_citation','requires_manual_review'},
    'evidence_support':{'directly_supported','reasonably_inferred','insufficient_evidence','contradicted_by_evidence','requires_manual_review'},
    'epistemic_classification':{'correctly_classified_observation','correctly_classified_inference',
        'appropriate_uncertainty','overstated_certainty','unsupported_assertion','requires_manual_review'},
}


def packet(report,observations,catalog):
    items=[]
    for row in report['findings']:
        candidates=[dict(canonical_key=key,value=catalog['facts'][key]['value'],basis=catalog['facts'][key]['basis'])
                    for key in row['mapping']['candidates'] if key in catalog['facts']]
        items.append(dict(finding_id=row['finding_id'],original_finding=row['finding'],
            cited_observations=row['finding']['evidence_ids'],
            evidence_excerpts=[dict(evidence_id=w['evidence_id'],resource=w['resource'],
                extracted_value=w['value'],selector=w['selector']) for w in row['evidence_witnesses']],
            candidate_ground_truth=candidates,automated_verdicts=row['verdicts'],
            review_reasons=row['manual_review_reasons'],review=dict(canonical_key=None,
                verdicts={dimension:None for dimension in LABELS},notes='')))
    return dict(format_version=1,evaluation_id=digest(encoded(report)),
        policy_sha256=report['policy_sha256'],reference_sha256=report['reference_sha256'],
        reviewer='',reviewed_at='',review_protocol='independent-review-v1-automated-verdicts-visible',
        blinding='Run IDs, condition labels, paths, and configuration are omitted. Evidence content can reveal its nature.',
        label_definitions={k:sorted(v) for k,v in LABELS.items()},evidence=observations,items=items)


def apply_review(report,decisions,catalog):
    if decisions['evaluation_id']!=digest(encoded(report)) or decisions['policy_sha256']!=report['policy_sha256'] \
            or decisions['reference_sha256']!=report['reference_sha256']:
        raise ValueError('Review is bound to a different evaluation/policy/reference')
    if digest(encoded(decisions['evidence']))!=report['delivered_evidence_sha256']:
        raise ValueError('Review evidence has been modified')
    if not isinstance(decisions.get('reviewer'),str) or not decisions['reviewer'].strip():
        raise ValueError('Reviewer identity is required')
    if not isinstance(decisions.get('review_protocol'),str) or not decisions['review_protocol'].strip():
        raise ValueError('Review protocol identity is required')
    stamp=datetime.fromisoformat(decisions['reviewed_at'].replace('Z','+00:00'))
    if stamp.tzinfo is None:raise ValueError('Review timestamp needs a timezone')
    originals={row['finding_id']:row for row in report['findings']}
    rows=deepcopy(originals);seen=set();changed=0
    for item in decisions['items']:
        fid=item['finding_id']
        if fid not in originals or fid in seen:raise ValueError('Unknown or duplicate review finding ID')
        seen.add(fid)
        if item['original_finding']!=originals[fid]['finding']:raise ValueError('Original finding was modified')
        decision=item['review'];verdicts=decision['verdicts']
        if not any(v is not None for v in verdicts.values()) and not decision['canonical_key']:continue
        if set(verdicts)!=set(LABELS) or any(v not in LABELS[k] for k,v in verdicts.items()):
            raise ValueError('Each reviewed finding needs all four valid dimensions')
        if not isinstance(decision['notes'],str) or not decision['notes'].strip():
            raise ValueError('Reviewed findings need an auditable rationale')
        row=rows[fid];row['automated_verdicts']=deepcopy(row['verdicts']);row['automated_mapping']=deepcopy(row['mapping'])
        if decision['canonical_key']:
            key=decision['canonical_key']
            if key not in catalog['facts']:raise ValueError('Review canonical key is outside this reference')
            fact=catalog['facts'][key]
            row.update(canonical_entity=fact['entity'],canonical_property=fact['property'],
                normalized_value=normalize(row['finding']['value'],fact),reference_value=fact['value'],
                basis=fact['basis'],evidence_witnesses=[])
            row['mapping']=dict(status='mapped',key=key,candidates=[key],method='independent manual review',
                                explanation=decision['notes'])
        if 'normalized_value' in decision:
            if not row['mapping']['key']:raise ValueError('Value translation requires a canonical key')
            row['normalized_value']=normalize(decision['normalized_value'],catalog['facts'][row['mapping']['key']])
        if verdicts['factual_correctness'] in ('correct','incorrect','partially_correct') and not row['mapping']['key']:
            raise ValueError('A factual verdict requires a canonical reference key')
        if verdicts['factual_correctness']=='correct':
            fact=catalog['facts'][row['mapping']['key']]
            if fact['basis']=='unknown' or not equal(row['normalized_value'],normalize(fact['value'],fact)):
                raise ValueError('Correct verdict needs an explicit reference-equivalent value, not a new invented fact')
        row['verdicts']=deepcopy(verdicts)
        row['reviewed']='requires_manual_review' not in verdicts.values()
        row['review_decision']=deepcopy(decision)
        row['manual_review_reasons']=(['Reviewer left a dimension unresolved.'] if
            'requires_manual_review' in verdicts.values() else [])
        changed+=1
    if not changed:raise ValueError('No completed reviewer decisions supplied')
    return list(rows.values())


def markdown(report,decisions,original):
    measured=report['measurements'];old=original.get('claim_ledger',[])
    old_by_id={r['finding_id']:r for r in old}
    factual=measured['factual_counts'];n=measured['total_findings']
    lines=['# Independent finding review','',f"Evaluation ID: `{decisions['evaluation_id']}`",'',
        'This is an exploratory pilot re-evaluation. Expanded and original catalog scores have different denominators.',
        '', '| Metric | Original | Improved |','|---|---:|---:|',
        f"| Total findings | {original.get('finding_count','not measured')} | {n} |",
        f"| Correct findings | {sum(r['factual_verdict']=='correct' for r in old)} | {factual.get('correct',0)} |",
        f"| Incorrect findings | {sum(r['factual_verdict']=='incorrect' for r in old)} | {factual.get('incorrect',0)} |",
        f"| Unmapped findings | {sum(r['factual_verdict']=='unscored' for r in old)} | {factual.get('unmapped',0)} |",
        f"| Unverifiable findings | {sum(r['factual_verdict']=='unverifiable' for r in old)} | {factual.get('unverifiable',0)} |",
        f"| Findings requiring review | Not measured | {measured['findings_requiring_review']} |",
        f"| Mapping coverage | {len([r for r in old if r['factual_verdict']!='unscored'])}/{len(old)} | "
            f"{measured['metrics']['mapping_coverage']['numerator']}/{n} |",
        f"| Resource coverage | {original.get('retrieval_fraction')} | {measured['metrics']['resource_coverage']['value']} |"]
    for title,key in (('Information coverage','information_coverage'),('Reporting coverage','reporting_coverage')):
        m=measured['metrics'][key]
        lines.append(f"| {title} | Not measured | {m['numerator']}/{m['denominator']} |")
    for item,row in zip(decisions['items'],report['findings']):
        old_label=old_by_id.get(row['finding_id'],{}).get('factual_verdict','not recorded')
        lines += ['',f"## {row['finding_id']}",'',row['finding']['claim'],'',
            f"Confidence: {row['finding']['confidence']}. Classification: {row['finding']['classification']}.",
            f"Original label: {old_label}. Canonical property: {row['mapping']['key'] or 'unresolved'}.",
            f"Mapping: {row['mapping']['method']}. {row['mapping']['explanation']}",'',
            '```json',json.dumps(row['verdicts'],indent=2),'```','',
            'Cited observations: '+', '.join(row['finding']['evidence_ids']),
            'Review reasons: '+('; '.join(row['manual_review_reasons']) or 'No unresolved automated dimension.'),
            '', 'Evidence extracts:', '```json',json.dumps(item['evidence_excerpts'],indent=2,ensure_ascii=False),'```']
    lines += ['','Full cited response evidence and editable reviewer fields are in review.json.',
              'Review notes must explain each completed decision. Do not edit original findings or evidence.','']
    return '\n'.join(lines)


def generate(run_id):
    path,report=evaluate_run(run_id)
    data=read_run(run_id);decisions=packet(report,data['delivered'],load())
    target=path/'review'
    target.mkdir(mode=0o700,exist_ok=False)
    write_json(target/'review.json',decisions)
    text=markdown(report,decisions,data['original'])
    with (target/'report.md').open('x',encoding='utf-8') as stream:
        (target/'report.md').chmod(0o600);stream.write(text)
    return target


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('run')
    args=parser.parse_args(argv)
    try:path=generate(args.run)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        parser.error(f'Review packet stopped: {type(exc).__name__}: {exc}')
    print(path)


if __name__=='__main__':main()
