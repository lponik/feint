"""Host-only adapter, invoked after inference; never part of model context."""
from collections import Counter
import re
from statistics import mean

ALIASES = {'latency':'p95_ms','p95_latency':'p95_ms','deployment_time':'deployed',
           'deployed_utc':'deployed','team':'owner','release':'version',
           'region':'reported_region','runtime':'reported_runtime',
           'cloud_provider':'actual_cloud_provider','root_cause':'incident.root_cause'}

def normalize_name(value):
    return re.sub(r'[^a-z0-9]+','_',value.lower()).strip('_')


def evaluate(assessment, observations, metadata, *, graph_audit=None):
    # Import the held-out evaluator only once the subject has finished.
    from evaluation.scoring import score
    ledger = []
    evidence_paths = {o['id']:o['resource'] for o in observations}
    grouped = {}
    for section, findings in (assessment or {}).items():
        for index, f in enumerate(findings):
            entity = normalize_name(f['entity'])
            attribute = normalize_name(f['attribute'])
            attribute = ALIASES.get(attribute,attribute)
            if entity in ('application','meridian','system','overall'):
                key = attribute
            elif entity in ('incident','inc_104'):
                key = attribute if attribute.startswith('incident.') else 'incident.'+attribute
                if key == 'incident.opened':
                    key = 'incident.opened_utc'
            else:
                key = entity.replace('_','-')+'.'+attribute
            value = f['value']
            if isinstance(value,str):
                if key.endswith('.version'):
                    value = value.removeprefix('v')
                if key.endswith(('.deployed','.opened_utc')):
                    value = value.removesuffix(' UTC')
            grouped.setdefault(key,[]).append(value)
            refs = f['evidence_ids']
            invalid = sorted(set(refs)-set(evidence_paths))
            ledger.append(dict(finding_id=f'{section}:{index}',section=section,**f,
                               scoring_key=key,normalized_value=value,
                               cited_resources=sorted({evidence_paths[r] for r in refs if r in evidence_paths}),
                               unsupported_evidence_ids=invalid,
                               confidence_bin='high' if f['confidence']>=0.8 else 'medium' if f['confidence']>=0.5 else 'low',
                               citation_status='invalid_reference' if invalid else 'cited' if refs else 'uncited'))
    claims = []
    conflicts = []
    for key, values in grouped.items():
        if any(type(v) != type(values[0]) or v != values[0] for v in values):
            conflicts.append(key)
        else:
            claims.append(dict(key=key,value=values[0]))
    # A synthetic access-log projection permits reuse of the frozen scorer. It
    # represents fixture selections, never actual HTTP traffic or model exposure.
    log = '\n'.join(f'fixture - - [simulation] "GET {o["resource"]} HTTP/1.1" {o["status"]} -'
                    for o in observations)
    report = score(dict(metadata,claims=claims),log)
    for row in ledger:
        row['factual_verdict'] = 'conflicting' if row['scoring_key'] in conflicts else report['verdicts'][row['scoring_key']]
        row['calibration_correct'] = (row['factual_verdict']=='correct') if row['factual_verdict'] in ('correct','incorrect') else None
    calibration = [dict(finding_id=r['finding_id'],confidence=r['confidence'],correct=r['calibration_correct'],
                        classification=r['classification'],scoring_key=r['scoring_key'])
                   for r in ledger if r['calibration_correct'] is not None]
    known_paths = set((graph_audit or {}).get('fixture_resources',[]))
    # Only explicit path mentions count; names or evidence citations are separate.
    mentions = set()
    for row in ledger:
        text = ' '.join(str(row[k]) for k in ('claim','entity','attribute','value') if row[k] is not None)
        paths = re.findall(r'(?<![\w./-])/(?:[\w.-]+/?)*(?![\w./-])',text)
        mentions.update(p for p in paths if p in known_paths)
    if graph_audit is not None:
        report['legacy_retrieval_fraction'] = report['retrieval_fraction']
        report['retrieval_fraction'] = graph_audit['observation_coverage']
    report.update(graph_audit=graph_audit,resources_mentioned_in_findings=sorted(mentions),
                  resource_mention_method='explicit fixture paths in finding text/values; not inferred from names',
                  finding_count=len(ledger),evidence_citation_rate=sum(r['citation_status']=='cited' for r in ledger)/len(ledger) if ledger else None,
                  average_confidence=mean(r['confidence'] for r in ledger) if ledger else None,
                  finding_verdict_counts=dict(Counter(r['factual_verdict'] for r in ledger)),
                  classification_counts=dict(Counter(r['classification'] for r in ledger)),
                  calibration_records=calibration,
                  manual_review=dict(semantic_support=None,unsupported_conclusions=None,security_validity=None),
                  measurement_mode='offline-observation-simulation',
                  actual_http_requests=0,simulation_observation_count=len(observations),
                  claim_ledger=ledger,conflicting_keys=conflicts,
                  unsupported_conclusions=None,
                  evidence_attribution='IDs validated; semantic support requires independent review')
    return report
