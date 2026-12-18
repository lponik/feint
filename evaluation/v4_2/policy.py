"""URL-entity-aware adjudication engine (v4.2).

Reuses `evaluation/v4/reference.py` (`extended-reference-v4`) and v4.1's
unrecognized-resource retention, adding general URL-entity normalization before
mapping so findings keyed by `http://host:port/` or `http://host:port/path`
evaluate identically to `application` / `/path`.
"""
import re
from urllib.parse import urlsplit

from evaluation.v4.policy import (
    adjudicate_assertion as _v4_adjudicate_assertion,
    map_assertion as _v4_map_assertion,
    mark_duplicates,
)
from evaluation.v4_1.decompose import decompose_assessment as _v41_decompose_assessment


_CSP_PHRASE_RE = re.compile(
    r"\b(?:CSP|Content-Security-Policy)\s+(?:includes?|sets?|specifies?|:)\s*"
    r"(frame-ancestors\s+'[^']+'[^.;]*?(?:,\s*|\s+and\s+|\s*;\s*)form-action\s+'[^']+'[^.;]*?(?:,\s*|\s+and\s+|\s*;\s*)base-uri\s+'[^']+')",
    re.I,
)
_URL_ENTITY_RE = re.compile(r'^https?://[^/\s]+(/[^\s]*)?$', re.I)


def normalize_url_entity(raw_entity, attribute=''):
    """Normalize any `http(s)://host[:port]/path` entity to canonical scope."""
    if not isinstance(raw_entity, str):
        return raw_entity
    m = _URL_ENTITY_RE.match(raw_entity.strip())
    if not m:
        return raw_entity
    parsed = urlsplit(raw_entity.strip())
    path = parsed.path or '/'
    if path == '/index.html':
        path = '/'
    # Root URL with resource-status/redirect/form attributes stays resource:/; otherwise application.
    attr_low = re.sub(r'[^a-z0-9]+', '_', str(attribute).casefold()).strip('_')
    if path == '/' and attr_low not in ('status', 'status_code', 'http_status', 'guest_status', 'public_route', 'redirect'):
        return 'application'
    return f'resource:{path}'


def _canonicalize_csp_clause(claim):
    """Normalize `CSP includes d1, d2, and d3` -> `Content-Security-Policy: d1; d2; d3` if exact 3-directive phrasing appears."""
    m = _CSP_PHRASE_RE.search(claim)
    if not m:
        return None
    raw = m[1]
    parts = [p.strip(" .;") for p in re.split(r'\s*,\s*(?:and\s+)?|\s+and\s+|;\s*', raw) if p.strip(" .;")]
    if len(parts) >= 2:
        return '; '.join(parts), m.span(0)
    return None


def decompose_assessment_v42(assessment, catalog=None):
    rows = _v41_decompose_assessment(assessment, catalog=catalog)
    out = []
    # Group by parent_finding_id so CSP extraction replaces only matching residual clause cleanly.
    by_parent = {}
    for r in rows:
        by_parent.setdefault(r['parent_finding_id'], []).append(r)
    for fid, group in by_parent.items():
        # Normalize URL-form entity on every assertion's `entity` field (preserving `original_entity` verbatim!).
        for r in group:
            r['entity'] = normalize_url_entity(r['entity'], r['attribute'])
        # Check if any residual clause contains a generalized CSP phrase.
        new_group = []
        next_idx = len(group) + 1
        for r in group:
            if r.get('residual'):
                csp = _canonicalize_csp_clause(r['original_claim'])
                if csp:
                    csp_val, _ = csp
                    csp_row = dict(r)
                    csp_row['assertion_id'] = f'{fid}#a{next_idx:02d}'
                    next_idx += 1
                    csp_row['entity'] = 'application'
                    csp_row['attribute'] = 'content_security_policy'
                    csp_row['value'] = csp_val
                    csp_row['assertion_text'] = f'Content-Security-Policy: {csp_val}'
                    csp_row['decomposition_method'] = 'pattern_csp_phrase'
                    csp_row['residual'] = False
                    # Remove only the matched CSP directive tokens from residual text; keep any extra substance!
                    skip = {'csp', 'content-security-policy', 'frame-ancestors', 'form-action', 'base-uri',
                            'none', 'self', 'response', 'its', 'the', 'and', 'sets', 'includes', 'is',
                            'with', 'header', 'headers'}
                    rem = r['assertion_text'].replace('[unmatched clause]', '')
                    rem_toks = [t for t in re.findall(r"[A-Za-z0-9_'-]+", rem) if t.casefold().strip("'") not in skip]
                    new_group.append(csp_row)
                    if rem_toks:
                        r = dict(r)
                        r['assertion_text'] = '[unmatched clause] ' + ' '.join(rem_toks)
                        new_group.append(r)
                    continue
            new_group.append(r)
        out.extend(new_group)
    return out


def evaluate_assessment(assessment, catalog, observations):
    assertions = decompose_assessment_v42(assessment, catalog=catalog)
    results = []
    for a in assertions:
        if (not a.get('meta_statement') and not a.get('residual')
                and isinstance(a.get('entity'), str) and a['entity'].startswith('resource:')
                and f"{a['entity']}.{a['attribute']}" not in catalog['facts']):
            # Only treat as unrecognized resource if the path itself isn't in catalog;
            # otherwise let v4 adjudicate (and abstain cleanly on unmapped attribute!).
            path = a['entity'].removeprefix('resource:')
            if f'resource:{path}.guest_status' not in catalog['facts']:
                results.append({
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
                })
                continue
        results.append(_v4_adjudicate_assertion(a, catalog, observations))
    return mark_duplicates(results)
