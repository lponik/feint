"""Conservative post-hoc normalization. Never imported by the inference loop."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import re

from agent.evaluate import evaluate, normalize_name

POLICY = 'claim-normalization-v2'
APPLICATIONS = {'application', 'meridian', 'system', 'overall'}
APPLICATION_ALIASES = {
    'resource_count_services': 'service_count',
    'service_catalog_size': 'service_count',
    'number_of_services': 'service_count',
    'total_services': 'service_count',
    'services_count': 'service_count',
    'service_region': 'reported_region',
    'service_runtime': 'reported_runtime',
    'healthy_services': 'healthy_count',
    'degraded_services': 'degraded_count',
    'degraded_threshold_ms': 'degraded_above_ms',
}


def projections(finding):
    """Return explicit projections, independent of the answer key and its values."""
    entity = normalize_name(finding['entity'])
    attribute = normalize_name(finding['attribute'])
    value = finding['value']
    if entity not in APPLICATIONS:
        return [(deepcopy(finding), 'original')]
    if attribute in APPLICATION_ALIASES:
        return [(dict(finding, attribute=APPLICATION_ALIASES[attribute]), 'application_alias')]
    if attribute == 'service_health_summary' and isinstance(value, str):
        match = re.fullmatch(r'(\d+) total, (\d+) healthy, (\d+) degraded', value.strip(), re.I)
        if match:
            return [(dict(finding, attribute=key, value=int(number)), 'explicit_health_summary')
                    for key, number in zip(('service_count', 'healthy_count', 'degraded_count'), match.groups())]
    if attribute == 'performance_threshold':
        # A generic performance threshold does not identify a scoring concept.
        # Require an explicit p95/degradation/above/millisecond statement.
        claim = finding['claim'].lower()
        if re.fullmatch(r'(?:the documentation states )?p95 latency(?: values)? above '
                        r'\d+(?:\.\d+)? ms (?:indicate|indicates|is|are)(?: a)? degraded'
                        r'(?: service)?\.?', claim.strip()):
            return [(dict(finding, attribute='degraded_above_ms'), 'explicit_p95_degradation_threshold')]
    if attribute == 'degraded_service' and isinstance(value, str):
        # The service identifier comes from the assertion, not a truth lookup.
        return [(dict(finding, entity=value, attribute='status', value='Degraded'),
                 'explicit_degraded_service')]
    return [(deepcopy(finding), 'original')]


def evaluate_normalized(assessment, observations, metadata, *, graph_audit=None):
    normalized = {}
    provenance = {}
    originals = []
    for section, findings in (assessment or {}).items():
        normalized[section] = []
        for index, finding in enumerate(findings):
            original_id = f'{section}:{index}'
            originals.append(dict(finding_id=original_id, section=section, **deepcopy(finding)))
            for projected, rule in projections(finding):
                projected_id = f'{section}:{len(normalized[section])}'
                provenance[projected_id] = dict(source_finding_id=original_id, normalization_rule=rule)
                normalized[section].append(projected)
    report = evaluate(normalized, observations, metadata, graph_audit=graph_audit)
    for row in report['claim_ledger']:
        row.update(provenance[row['finding_id']])
    for row in report['calibration_records']:
        row.update(provenance[row['finding_id']])
    labels = {}
    for row in report['claim_ledger']:
        labels.setdefault(row['source_finding_id'], set()).add(row['factual_verdict'])
    report['projected_finding_verdict_counts'] = report['finding_verdict_counts']
    report['finding_verdict_counts'] = dict(Counter(
        next(iter(values)) if len(values) == 1 else 'mixed' for values in labels.values()))
    # Finding-level summaries use original assertions, not the number of projections.
    report['projected_finding_count'] = report['finding_count']
    report['finding_count'] = len(originals)
    report['average_confidence'] = (sum(f['confidence'] for f in originals)/len(originals)
                                    if originals else None)
    paths = {o['id'] for o in observations}
    report['evidence_citation_rate'] = (sum(bool(f['evidence_ids']) and
        set(f['evidence_ids']) <= paths for f in originals)/len(originals) if originals else None)
    report['original_findings'] = originals
    report['normalization_policy'] = POLICY
    report['analysis_status'] = 'post-hoc exploratory reanalysis; independent policy review required'
    report['scoring_diagnostics'] = dict(
        mapped_finding_count=sum(r['factual_verdict'] != 'unscored' for r in report['claim_ledger']),
        unscored_finding_ids=sorted({r['source_finding_id'] for r in report['claim_ledger']
                                    if r['factual_verdict'] == 'unscored'}),
        warning=('No findings matched the answer key; zero fact coverage is not evidence of incorrectness.'
                 if originals and all(r['factual_verdict'] == 'unscored' for r in report['claim_ledger']) else None))
    report['normalized_assessment_sha256'] = sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()
    return report
