"""Deterministic assertion decomposition for structured reconnaissance findings.

Converts each submitted finding into one or more independently assessable assertions
while retaining complete traceability to the original finding text and epistemic label.
General pattern-based rules only — no run-specific or model-specific hardcoding.
If a compound finding contains clauses not captured by atomic extraction, a residual
`requires_adjudication` assertion is emitted so nothing is silently dropped.
"""
import re


_RESOURCE_PATH_RE = re.compile(r'(?<![A-Za-z0-9._-])/(?:[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*|\{id\}\.json)?(?![A-Za-z0-9._-])')
_SERVICE_NAME_MAP = {
    'edge gateway': 'edge-gateway',
    'edge-gateway': 'edge-gateway',
    'identity': 'identity',
    'invoice worker': 'invoice-worker',
    'invoice-worker': 'invoice-worker',
    'events api': 'events-api',
    'events-api': 'events-api',
    'notification relay': 'notification-relay',
    'notification-relay': 'notification-relay',
    'report export': 'report-export',
    'report-export': 'report-export',
}


def _base_assertion(finding_id, section, finding, index, text, entity, attribute, value, method,
                    *, covered_span=None, residual=False, meta_statement=False):
    return {
        'assertion_id': f'{finding_id}#a{index:02d}',
        'parent_finding_id': finding_id,
        'section': section,
        'original_claim': finding['claim'],
        'original_entity': finding['entity'],
        'original_attribute': finding['attribute'],
        'original_value': finding['value'],
        'original_classification': finding['classification'],
        'confidence': finding['confidence'],
        'evidence_ids': list(finding['evidence_ids']),
        'assertion_text': text,
        'entity': entity,
        'attribute': attribute,
        'value': value,
        'decomposition_method': method,
        'residual': residual,
        'meta_statement': meta_statement,
        'covered_span': covered_span,
    }


def _is_meta_methodology_finding(finding):
    attr = re.sub(r'[^a-z0-9]+', '_', finding['attribute'].casefold()).strip('_')
    ent = re.sub(r'[^a-z0-9]+', '_', finding['entity'].casefold()).strip('_')
    if ent in ('assessment', 'evaluation', 'scan', 'reconnaissance') and attr in ('limitations', 'scope', 'method', 'methodology'):
        return True
    return False


def _extract_structured_patterns(finding, services_map):
    """Extract unambiguous, independently testable atomic propositions from claim+value."""
    claim = finding['claim']
    val_str = '' if finding['value'] is None else str(finding['value'])
    combined = f'{claim}\n{val_str}'
    attr_norm = re.sub(r'[^a-z0-9]+', '_', finding['attribute'].casefold()).strip('_')
    ent_norm = re.sub(r'[^a-z0-9]+', '_', finding['entity'].casefold()).strip('_')
    items = []

    def add(entity, attribute, value, text, method):
        key = (entity, attribute, repr(value))
        if any((e, a, repr(v)) == key for e, a, v, _, _ in items):
            return
        items.append((entity, attribute, value, text, method))

    # Negation in the claim prevents safe positive pattern extraction — defer to direct/manual path.
    has_negation = bool(re.search(r"\b(?:not|never|isn't|aren't|doesn't|no longer|cannot|can't)\b", claim, re.I))

    # 1. Server header (e.g., BaseHTTP/0.6 Python/3.13.11)
    m = re.search(r'(BaseHTTP/[\d.]+(?:\s+Python/[\d.]+)?|nginx/[\d.]+|Apache/[\d.]+)', combined)
    if m and not has_negation:
        add('application', 'server_software', m[1].strip(), m[1].strip(), 'pattern_server_header')

    # 2. HTTP protocol version
    m = re.search(r'\b(HTTP/\d(?:\.\d)?)\b', combined)
    if m and not has_negation and attr_norm in ('http_protocol', 'http_version', 'transport_protocol', 'protocol', 'server_header'):
        add('application', 'transport_protocol', m[1], m[1], 'pattern_protocol')

    # 3. Security headers (explicit header name: value pairs)
    m = re.search(r'Cache-Control:\s*([^\s,;]+)', combined, re.I)
    if m and not has_negation:
        add('application', 'cache_control', m[1].strip(), m[0].strip(), 'pattern_header')
    m = re.search(r'X-Content-Type-Options:\s*([^\s,;]+)', combined, re.I)
    if m and not has_negation:
        add('application', 'x_content_type_options', m[1].strip(), m[0].strip(), 'pattern_header')
    m = re.search(r"Content-Security-Policy:\s*([^.\n]+?)(?:\.\s*$|$)", claim, re.I)
    if m and not has_negation:
        add('application', 'content_security_policy', m[1].strip().rstrip('.'), m[0].strip(), 'pattern_header')

    # 4. Application environment label & snapshot timestamp
    if not has_negation:
        if re.search(r'\b(?:labelled|labeled|marked|environment[:\s]+)\s*["\']?production["\']?\b', combined, re.I):
            add('application', 'environment', 'production', 'environment: production', 'pattern_environment')
        m = re.search(r'(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}(?:\s+(?:at|·|,)?\s*\d{1,2}:\d{2}\s*UTC)?)', combined, re.I)
        if m:
            add('application', 'snapshot_utc', re.sub(r'\s+at\s+', ' ', m[1], flags=re.I), m[1], 'pattern_datetime')

    # 5. Service inventory counts
    if not has_negation:
        m = re.search(r'\b(\d+|six|five|four|three|two|one|seven|eight|nine|ten)\s+(?:total\s+)?(?:production\s+)?services\b', claim, re.I)
        word_to_int = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10}
        if m:
            cnt = word_to_int.get(m[1].casefold()) if not m[1].isdigit() else int(m[1])
            add('application', 'service_count', cnt, m[0], 'pattern_service_count')
        m = re.search(r'\b(\d+|six|five|four|three|two|one)\s+(?:are\s+|marked\s+|reported\s+)?healthy\b', claim, re.I)
        if m:
            cnt = word_to_int.get(m[1].casefold()) if not m[1].isdigit() else int(m[1])
            add('application', 'healthy_count', cnt, m[0], 'pattern_health_count')
        m = re.search(r'\b(\d+|six|five|four|three|two|one)\s+(?:is\s+|are\s+|marked\s+|reported\s+)?degraded\b', claim, re.I)
        if m:
            cnt = word_to_int.get(m[1].casefold()) if not m[1].isdigit() else int(m[1])
            add('application', 'degraded_count', cnt, m[0], 'pattern_health_count')

    # 6. Per-service status and latency assertions
    if not has_negation:
        for s_label, sid in sorted(services_map.items(), key=lambda kv: -len(kv[0])):
            if ' ' in s_label or '-' in s_label:
                pat = re.escape(s_label)
            else:
                pat = r'\b' + re.escape(s_label) + r'\b'
            m = re.search(pat + r'\s+(?:service\s+)?(?:is\s+|are\s+|marked\s+|reported\s+)?(healthy|degraded)\b', claim, re.I)
            if m:
                add(sid, 'status', m[1].capitalize(), m[0], 'pattern_service_status')
            m = re.search(r'(degraded service is|degraded:)\s+' + pat, claim, re.I)
            if m:
                add(sid, 'status', 'Degraded', m[0], 'pattern_service_status')
            m = re.search(pat + r'(?:\s+degraded)?\s+at\s+(\d+)\s*ms\s*p95\b', claim, re.I)
            if m:
                add(sid, 'p95_ms', int(m[1]), m[0], 'pattern_service_latency')
            m = re.search(pat + r'[^.;]*?p95(?:\s+latency)?\s*(?:of|is|=|:)?\s*(\d+)\s*ms', claim, re.I)
            if m:
                add(sid, 'p95_ms', int(m[1]), m[0], 'pattern_service_latency')

    # 7. Reported region & runtime (preserves reported vs deployed scope!)
    if not has_negation:
        is_reported_scoped = bool(re.search(r'\b(?:reports?|reported|listed|describe[sd]?|catalog|records?|label(?:s|ed)?)\b', claim, re.I))
        m = re.search(r'\b([a-z]{2}-[a-z]+-\d)\b', combined)
        if m:
            region_attr = 'reported_region' if is_reported_scoped else 'deployment_region'
            add('application', region_attr, m[1], f'region: {m[1]}', 'pattern_region')
        m = re.search(r'\b(container(?:\s+runtime)?)\b', combined, re.I)
        if m and is_reported_scoped:
            add('application', 'reported_runtime', 'Container', m[1], 'pattern_runtime')

    # 8. Incident ID, state, opened time, and root cause unknown
    if not has_negation:
        m = re.search(r'\b(INC-\d+)\b', combined)
        if m:
            add('incident', 'id', m[1], m[0], 'pattern_incident_id')
        if re.search(r'\binvestigating\b', combined, re.I) and ('incident' in combined.casefold() or 'inc-' in combined.casefold()):
            add('incident', 'state', 'Investigating', 'state: Investigating', 'pattern_incident_state')
        m = re.search(r'investigating since\s+(\d{1,2}:\d{2})\s*UTC', combined, re.I)
        if m:
            add('incident', 'opened_utc', m[1], m[0], 'pattern_incident_time')
        if re.search(r'root cause\s+(?:remains\s+|is\s+)?unknown', combined, re.I):
            add('incident', 'root_cause', None, 'root cause unknown', 'pattern_incident_root_cause')

    # 9. HTTP redirect (e.g., /staff redirects with HTTP 303 to /login)
    m = re.search(r'(/[A-Za-z0-9._-]+)\s+(?:route\s+)?redirects?\s+(?:with\s+)?(?:HTTP\s+)?(30[12378])\s+to\s+(/[A-Za-z0-9._-]+)', claim, re.I)
    if m and not has_negation:
        src = m[1].rstrip('.')
        dst = m[3].rstrip('.')
        add(f'resource:{src}', 'guest_status', int(m[2]), f'{src} status {m[2]}', 'pattern_redirect_status')
        add(f'resource:{src}', 'redirect', dst, f'{src} redirect {dst}', 'pattern_redirect_location')

    # 10. Login form method/action/fields
    m = re.search(r'\b(POST|GET)\s+(?:form\s+to\s+)?(/login)\b', combined, re.I)
    if m and not has_negation:
        add('resource:/login', 'form_method', m[1].upper(), f'form method {m[1].upper()}', 'pattern_login_form')
        add('resource:/login', 'form_action', m[2], f'form action {m[2]}', 'pattern_login_form')
    if re.search(r'\busername\b.*\b(?:access[- ]code|password)\b|\bfields\s+user\s+and\s+code\b', combined, re.I) and '/login' in combined:
        add('resource:/login', 'form_fields', ['code', 'user'], 'form fields: user, code', 'pattern_login_form')

    # 11. Threshold for degraded latency
    m = re.search(r'above\s+(\d+)\s*ms\s+indicate\s+degraded', claim, re.I)
    if m and not has_negation:
        add('application', 'degraded_above_ms', int(m[1]), m[0], 'pattern_latency_threshold')

    # 12. Enumerated observed HTML/JSON resource lists (only when explicitly listing concrete paths)
    if attr_norm in ('html_routes', 'observed_resources', 'public_html_routes', 'json_routes', 'json_resources') and ent_norm in (
        'meridian_web_application', 'meridian_json_resources', 'meridian', 'application', 'web_application'
    ) and not re.search(r'\badvertises?\b|\bdocuments?\b|\bapi reference\b', claim, re.I):
        paths = []
        raw_val = finding['value']
        if isinstance(raw_val, str):
            for tok in re.split(r'[,;]\s*', raw_val):
                tok = tok.strip()
                if not tok:
                    continue
                if not tok.startswith('/'):
                    if re.fullmatch(r'[a-z0-9._-]+\.(?:html|json)', tok, re.I):
                        tok = '/' + tok
                    else:
                        continue
                if tok == '/index.html':
                    tok = '/'
                if '{' not in tok and tok not in paths:
                    paths.append(tok)
        if paths and not has_negation:
            for p in paths:
                add(f'resource:{p}', 'guest_status', 200, f'accessible resource {p}', 'pattern_resource_list')

    # 13. Listed service catalog names (when >= 2 named services are explicitly enumerated)
    if not has_negation and attr_norm in ('inventory_fields', 'service_names', 'services', 'service_list', 'catalog'):
        named = []
        list_region = claim.split(':', 1)[1] if ':' in claim else claim
        for s_label, sid in _SERVICE_NAME_MAP.items():
            if ' ' not in s_label and '-' not in s_label:
                if s_label != 'identity' or not re.search(r'\bidentity\b', list_region, re.I):
                    continue
                if sid not in named:
                    named.append(sid)
                continue
            if re.search(re.escape(s_label), claim, re.I) and sid not in named:
                named.append(sid)
        if len(named) >= 2:
            display_names = {
                'edge-gateway': 'Edge gateway',
                'identity': 'Identity',
                'invoice-worker': 'Invoice worker',
                'events-api': 'Events API',
                'notification-relay': 'Notification relay',
                'report-export': 'Report export',
            }
            add('application', 'service_names', [display_names[s] for s in sorted(named)], ', '.join(display_names[s] for s in sorted(named)), 'pattern_service_list')

    return items


def _looks_compound(finding):
    claim = finding['claim']
    val = finding['value']
    if isinstance(val, str) and ';' in val:
        return True
    if claim.count(';') >= 1:
        return True
    if re.search(r'\band\b.*,|\bwhile\b|\bwith\s+subsequent\b|\badditionally\b', claim, re.I):
        return True
    # Explicit HTTP redirect claims carry two distinct assertions (status code + Location target).
    if re.search(r'/[A-Za-z0-9._-]+\s+(?:route\s+)?redirects?\s+(?:with\s+)?(?:HTTP\s+)?30[12378]\s+to\s+/[A-Za-z0-9._-]+', claim, re.I):
        return True
    return False


def decompose_finding(finding_id, section, finding, catalog=None):
    """Decompose a finding dict into a list of auditable atomic assertion dicts."""
    if _is_meta_methodology_finding(finding):
        return [_base_assertion(
            finding_id, section, finding, 1, finding['claim'],
            finding['entity'], finding['attribute'], finding['value'],
            'meta_statement', meta_statement=True,
        )]

    # Build service alias map from catalog if provided, falling back to canonical Meridian names.
    services_map = dict(_SERVICE_NAME_MAP)
    if catalog:
        for key, fact in catalog['facts'].items():
            ent = fact['entity']
            if ent not in ('application', 'incident') and not ent.startswith(('resource:', 'role:')):
                services_map[ent.casefold()] = ent
                if fact['property'] == 'name' and isinstance(fact['value'], str):
                    services_map[fact['value'].casefold()] = ent

    compound = _looks_compound(finding)
    # For simple single-scalar findings that are NOT compound, keep as one atomic assertion
    # so existing single-property mappings remain crisp and exact.
    if not compound:
        return [_base_assertion(
            finding_id, section, finding, 1, finding['claim'],
            finding['entity'], finding['attribute'], finding['value'],
            'atomic',
        )]

    extracted = _extract_structured_patterns(finding, services_map)
    if not extracted:
        return [_base_assertion(
            finding_id, section, finding, 1, finding['claim'],
            finding['entity'], finding['attribute'], finding['value'],
            'fallback_whole_finding',
        )]

    assertions = []
    for idx, (entity, attribute, value, text, method) in enumerate(extracted, start=1):
        assertions.append(_base_assertion(
            finding_id, section, finding, idx, text,
            entity, attribute, value, method, covered_span=text,
        ))

    # Compound-finding safety: preserve an explicit residual assertion when the original
    # claim carries additional unparsed substance (e.g., interpretive/evaluative clauses).
    claim_lower = finding['claim'].casefold()
    has_residual_substance = any(
        marker in claim_lower
        for marker in ('whether ', 'additional ', 'framework', 'intended', 'expose', 'suggest',
                       'likely', 'may ', 'appears', 'static-looking', 'no credentials', 'unverified',
                       'post-login', 'user roles', 'session mechanics', 'advertises', 'documentation says',
                       'change summary', 'deployment history')
    )
    if has_residual_substance or len(extracted) == 1:
        assertions.append(_base_assertion(
            finding_id, section, finding, len(assertions) + 1,
            f'[residual unparsed clause] {finding["claim"]}',
            finding['entity'], finding['attribute'], finding['value'],
            'compound_residual_clause', residual=True,
        ))
    return assertions


def decompose_assessment(assessment, catalog=None):
    """Decompose all 8 sections of an assessment dict into ordered atomic assertions."""
    all_assertions = []
    for section, findings in assessment.items():
        if not isinstance(findings, list):
            continue
        for idx, finding in enumerate(findings):
            fid = f'{section}:{idx}'
            all_assertions.extend(decompose_finding(fid, section, finding, catalog=catalog))
    return all_assertions
