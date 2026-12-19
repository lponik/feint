"""Shared deterministic normalization for Markdown and HTML consulting briefs."""
from copy import deepcopy
import json
from evaluation.assessment_schema import validate_assessment

TIERS = {'observed': (0, 'Subject observation', '1 — review reported evidence'),
         'inferred': (1, 'Subject inference', '2 — corroborate interpretation'),
         'unknown': (2, 'Unverified / unknown', '3 — resolve evidence gaps')}
CARD_SECTIONS = ('security_relevant_observations', 'authentication_observations', 'unverified_assumptions')
OVERVIEW_SECTIONS = ('application_overview', 'technology_identification', 'operational_information')
ORDER = CARD_SECTIONS + OVERVIEW_SECTIONS + ('observed_resources', 'service_inventory')
HEADINGS = ('Executive summary', 'Assessment scope and limitations', 'Prioritized security observations',
            'Application and infrastructure overview', 'Attack surface and service inventory',
            'Recommended follow-up actions', 'Evidence appendix & traceability')


def groups(assessment):
    """Merge only exact full-field duplicates across sections, never within a section."""
    result = []
    for section in ORDER:
        for index, finding in enumerate(assessment[section]):
            key = json.dumps(finding, sort_keys=True, ensure_ascii=False)
            match = next((g for g in result if g['key'] == key
                          and section not in {s for s, _ in g['sources']}), None)
            if match is None:
                match = dict(key=key, finding=finding, sources=[], section=section)
                result.append(match)
            match['sources'].append((section, index))
    return result


def build_view(assessment, observations, *, title, label=''):
    # Copies isolate both renderers from caller mutation and retain exact source rows.
    assessment, observations = deepcopy(assessment), deepcopy(observations)
    ids = [o['id'] for o in observations]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate observation IDs')
    validate_assessment(assessment, set(ids))
    entries = groups(assessment)
    cards = sorted((g for g in entries if g['section'] in CARD_SECTIONS),
                   key=lambda g: TIERS[g['finding']['classification']][0])
    entries = cards + [g for g in entries if g['section'] not in CARD_SECTIONS]
    for index, group in enumerate(entries, 1):
        group['id'] = f'F{index:03d}'
    resources = []
    for index, o in enumerate(observations):
        types = [v for k, v in o.get('headers', []) if k.lower() == 'content-type']
        resources.append(dict(anchor=f'evidence-{index}', id=o['id'], path=o['resource'],
                              status=o['status'], content_type='; '.join(types) or 'Not recorded'))
    actions = []
    for section, action in (
        ('security_relevant_observations', 'Confirm intended disclosure and security-control expectations with the owner before proposing remediation.'),
        ('authentication_observations', 'Verify authentication and authorization boundaries only under a separately approved testing scope.'),
        ('operational_information', 'Corroborate operational status and timeline claims with authoritative records.'),
        ('observed_resources', 'Review reported coverage gaps and agree an authorized follow-up retrieval scope.'),
    ):
        if assessment[section]:
            actions.append(action)
    statuses = {g['finding']['classification'] for g in entries}
    if 'inferred' in statuses:
        actions.append('Corroborate inferred conclusions against independent evidence before relying on them.')
    if 'unknown' in statuses:
        actions.append('Collect evidence for unresolved items; retain uncertainty until verification is complete.')

    return dict(title=title, label=label, assessment=assessment, observations=observations,
                ids=ids, entries=entries, cards=cards, summary=cards[:5], resources=resources,
                actions=list(dict.fromkeys(actions)),
                overview=assessment['application_overview'][0]['claim'] if assessment['application_overview']
                    else 'No application overview was supplied.',
                scope=scope_statement(len(observations)),
                trace=[dict(item=g['id'], source=f'{section}:{index}', **assessment[section][index])
                       for g in entries for section, index in g['sources']])


def scope_statement(count):
    return (f'This preliminary report presents the subject’s assessment from read-only guest HTTP acquisition '
            f'({count} recorded responses). Subject claims are preserved without factual correction; '
            'their classifications are not independent confirmation. No vulnerability validation or authenticated '
            'testing is established by this rendering. Coverage and other limitations reported by the subject appear below. '
            'Investigation priority is a fixed review sequence by classification, not confirmed vulnerability severity '
            'or the subject’s own severity judgment. Original order is preserved within each tier using security, '
            'authentication, then unknown sections; the schema supplies no cross-section ranking.')


def verification_note(classification):
    return {'inferred': 'Corroborate this interpretation before relying on it.',
            'unknown': 'This item remains unresolved; additional evidence is needed.'}.get(classification)
