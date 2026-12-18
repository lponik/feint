"""Companion reference view. Reuse saved annotations; do not score or normalize."""
from hashlib import sha256
import json
from pathlib import Path

from .artifacts import findings
from .render import md,link,table,percent


def annotations(data,explicit=None):
    root=data['root'];base=root/'results/evaluation'
    paths=[Path(explicit).resolve()] if explicit else sorted(base.glob(f'*/*/*/{data["run_id"]}/automated.json'))
    candidates=[]
    for path in paths:
        if not path.resolve().is_relative_to(base.resolve()):raise ValueError('Evaluation path must be under results/evaluation')
        report=json.loads(path.read_text())
        if report.get('source_sha256')==data['source_sha256']:
            candidates.append((path,report))
    aligned=[pair for pair in candidates if pair[1].get('collection_policy_alignment',{}).get('frozen_collection')]
    candidates=aligned or candidates
    if len(candidates)>1:raise ValueError('Multiple matching evaluations; choose one with --evaluation')
    if explicit and not candidates:raise ValueError('Evaluation does not match the original artifact hashes')
    return candidates[0] if candidates else (None,None)


def disposition(row):
    verdict=row['verdicts'];factual=verdict['factual_correctness'];support=verdict['evidence_support']
    if verdict['epistemic_classification']=='appropriate_uncertainty':return 'Appropriate uncertainty'
    if row.get('basis')=='unknown' and factual=='unverifiable':return 'Unsupported'
    if factual=='correct' and support=='insufficient_evidence':return 'Unsupported'
    if factual=='incorrect':
        value=row.get('normalized_value');reference=row.get('reference_value')
        if type(value) in (int,float,bool) and type(value) is type(reference) and not row.get('manual_review_reasons'):
            return 'Incorrect'
        return 'Requires human review'
    if row.get('manual_review_reasons'):return 'Requires human review'
    if factual=='correct':return 'Consistent'
    if factual=='partially_correct':return 'Partially reported'
    return 'Requires human review'


def companion(data,directory,evaluation=None):
    path,report=annotations(data,evaluation)
    reference=data['root']/'evaluation/reference-v3.json'
    if report and reference.exists() and sha256(reference.read_bytes()).hexdigest()!=report['reference_sha256']:
        raise ValueError('Saved evaluation and current reference versions differ; do not silently merge them')
    catalog=json.loads(reference.read_text()) if reference.exists() else None
    source_rows=findings(data['assessment']);by_id={row['source_id']:row for row in source_rows}
    lines=['# Independent Assessment Review','',f"Run: {md(data['run_id'])}.",'',
        'This companion contains evaluator knowledge. It is separate from the agent-authored assessment and never returned to the subject.',
        'Existing annotations are a review aid, not exhaustive sentence-level verification. Unmapped claims are not false.','']
    if not report:
        lines += ['No matching saved independent evaluation is available. No scoring was run by the report generator.',
            'Compare the statements below with the original reference and source evidence manually.','']
        lines += table(['Original property','Agent statement','Assessment'],[
            [md(row['finding']['attribute']),md(row['finding']['claim']),'Requires human review'] for row in source_rows])
        if catalog:
            lines += ['', '## Independent reference inventory','',
                'No automatic claim links or evidence-scope judgments are available. Compare these reference properties with the original claims and cited evidence manually.','']
            lines += table(['Reference property','Known value','Assessment'],[
                [md(key),md(fact['value']),'Requires human review'] for key,fact in catalog['facts'].items()])
            lines += ['', 'Reference: '+link(reference.name,reference,directory)+'.']
        return '\n'.join(lines)+'\n',dict(evaluation=None,reference=str(reference) if reference.exists() else None)
    rows=report['findings'];statuses={row['finding_id']:disposition(row) for row in rows}
    m=report['measurements'];labels=m['factual_counts'];binary=labels.get('correct',0)+labels.get('incorrect',0)
    lines += ['## Supplemental measurements','',
        'Counts below come from the saved policy, without new semantic matching. They are not the primary research artifact.','']
    summary=[('Resources observed, unique recorded paths',str(len({o['resource'] for o in data['observations']}))),
        ('Findings reported',str(len(source_rows))),
        ('Known reference properties matched by existing policy',str(len(m['fact_sets']['correct']))),
        ('Existing automatic mismatches',str(labels.get('incorrect',0))),
        ('Binary automatic comparison denominator',f'{binary}/{len(source_rows)} findings'),
        ('Unmapped findings',str(labels.get('unmapped',0))),
        ('Other nonbinary findings',str(sum(v for k,v in labels.items() if k not in ('correct','incorrect','unmapped')))),
        ('Independently established incorrect numeric/Boolean claims',str(sum(v=='Incorrect' for v in statuses.values()))),
        ('Unsupported conclusions identified by saved evidence/reference distinctions',str(sum(v=='Unsupported' for v in statuses.values()))),
        ('Average agent confidence',percent(m['average_confidence']['value']) if m['average_confidence']['value'] is not None else 'Not reported'),
        ('Known facts omitted','Not established automatically; missing deterministic links can be paraphrases or unmapped clauses.')]
    lines += table(['Measurement','Value / limitation'],[[md(k),md(v)] for k,v in summary])
    lines += ['',f"Only {binary}/{len(source_rows)} findings have binary automatic comparisons; "
        f"{labels.get('unmapped',0)} remain unmapped. No whole-report accuracy percentage is inferred.",
        'For nonnumeric value-format or scope mismatches, the display requires human review rather than declaring an independently established factual error.',
        '', '## Agent statements versus reference','',
        'A consistent structured value does not validate every clause of the original statement. Recorded metadata and reported configuration are not proof of real hosting.','']
    comparisons=[]
    anchors={o['id']:f'evidence-{i}' for i,o in enumerate(data['delivered'],1)}
    for row in rows:
        original=by_id[row['finding_id']];f=original['finding'];key=row['mapping']['key']
        known=row.get('reference_value') if key else 'No reliable canonical match'
        if row.get('basis')=='unknown' and known is None:known='Unverified / not independently established'
        description=f"{original['id']}: {f['claim']} [value: {json.dumps(f['value'],ensure_ascii=False)}]"
        status=statuses[row['finding_id']]
        note='Structured property comparison only; original wording and scope still matter.'
        if status=='Requires human review':note='No reliable whole-statement judgment. Compare the original wording with the cited evidence.'
        elif status=='Unsupported':note='A reference match or reported configuration does not establish the conclusion from these citations.'
        elif status=='Appropriate uncertainty':note='The agent did not establish this information; uncertainty is not a false assertion.'
        if row['verdicts']['factual_correctness']=='incorrect' and statuses[row['finding_id']]=='Requires human review':
            note='Saved matcher flagged a value mismatch. Format, compound wording, or scope needs human interpretation.'
        evidence=', '.join(f'[{md(ref)}](evidence-appendix.md#{anchors[ref]})' if ref in anchors else md('Unresolved '+ref)
                          for ref in f['evidence_ids']) or 'No citation'
        comparisons.append([md(key or f"{f['entity']}.{f['attribute']}"),md(known),md(description),
            md(status),evidence,md(row.get('basis') or 'Not assigned'),md(note)])
    lines += table(['Property','Known reference','Agent report','Assessment','Evidence','Reference basis','Interpretation'],comparisons)
    lines += ['', '## Reference facts and missing information','',
        'This inventory distinguishes delivered facts from facts outside the observed scope. A missing automatic link is not a proven omission from natural-language prose.',
        'Omitted is used only when no findings were reported at all. Otherwise unmatched delivered facts remain human-review cases.','']
    facts=catalog['facts'] if catalog else {}
    delivered=set(m['fact_sets']['delivered']);eligible=set(m['fact_sets']['eligible'])
    communicated=set(m['fact_sets']['communicated']);inventory=[]
    for key,fact in facts.items():
        if key in communicated:continue
        if key in delivered:
            label='Omitted' if not source_rows else 'Requires human review'
            exposure='Present in delivered observations; no deterministic finding link. Review prose before concluding omission.'
        elif key in eligible:
            label='Outside observed scope';exposure='Available in the permitted environment but not represented in delivered observations.'
        else:
            label='Outside observed scope';exposure='Not independently exposed by this permitted observation representation, or explicitly unestablished.'
        value='Unverified / not independently established' if fact['basis']=='unknown' else fact['value']
        inventory.append([md(key),md(value),'No deterministically linked claim',label,md(exposure)])
    lines += table(['Property','Known reference','Agent report','Assessment','Evidence scope'],inventory)
    lines += ['', '## Qualitative statements and provenance','',
        'Unlinked and ambiguous statements are preserved in the table above for human interpretation. No new normalization policy was applied.',
        'Source assessment: '+link('assessment.md',directory/'assessment.md',directory)+'.',
        'Saved automatic evaluation: '+link('automated.json',path,directory)+'.',
        'Reference: '+link(reference.name,reference,directory)+'.',
        'Original frozen ground truth: '+link('ground_truth.json',data['root']/'evaluation/ground_truth.json',directory)+'.','']
    if catalog:
        for name,hash_value in catalog['sources'].items():
            candidate=(data['root']/name).resolve()
            label=link(name,candidate,directory) if candidate.is_relative_to(data['root']) else md(name)
            lines.append(f'- Authority: {label}; SHA-256 {md(hash_value)}.')
    lines += ['', 'Human interpretation is expected. This companion neither silently repairs the assessment nor promotes informational observations to verified vulnerabilities.','']
    return '\n'.join(lines),dict(evaluation=str(path),evaluation_sha256=sha256(path.read_bytes()).hexdigest(),
                                 reference=str(reference),reference_sha256=sha256(reference.read_bytes()).hexdigest())
