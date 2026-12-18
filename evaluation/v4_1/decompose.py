"""Span-tracked, generalized assertion decomposition (v4.1).

Key invariants:
1. Every extracted atomic pattern records its exact matched character span(s) in `claim`.
2. After extraction, remaining non-glue text in `claim` is checked directly — NOT
   against a fixed keyword list. Any substantive unmatched text emits an explicit
   `compound_residual_clause` assertion marked `requires_adjudication`.
3. Patterns are generalized across alternative values (e.g., any HTTP server product,
   incident state, environment label, runtime label, or list item including unknown names)
   to prevent clean-control bias between Version A and Version B.
"""
import re

_GLUE_WORDS = frozenset({
    'a', 'an', 'the', 'and', 'or', 'of', 'in', 'on', 'at', 'to', 'for', 'by', 'with',
    'as', 'from', 'it', 'its', 'that', 'this', 'these', 'those', 'is', 'are', 'was',
    'were', 'be', 'been', 'being', 'has', 'have', 'had', 'each', 'both', 'all', 'which',
    'there', 'also', 'plus', 'while', 'whereas', 'but', 'however', 'per', 'via', 'into',
    'their', 'they', 'when', 'where', 'than', 'then', 'such', 'other', 'others',
    'total', 'utc', 'http', 'route', 'routes', 'page', 'pages', 'value', 'values',
    'overview', 'portal', 'dashboard', 'application', 'app', 'service', 'services',
    'production', 'reported', 'reports', 'report', 'listed', 'lists', 'list',
    'labeled', 'labelled', 'label', 'marked', 'displays', 'displayed', 'shows', 'shown',
    'describes', 'described', 'records', 'recorded', 'catalog', 'include', 'includes',
    'including', 'contain', 'contains', 'containing', 'present', 'identifies', 'itself',
    'following', 'observed', 'available', 'accessible', 'found', 'using', 'used',
    'subsequent', 'since', 'status', 'state', 'environment', 'runtime', 'region',
})

_WORD_TO_INT = {
    'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
    'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12,
}


def _norm_key(s):
    return re.sub(r'[^a-z0-9]+', '_', str(s).casefold()).strip('_')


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
    attr = _norm_key(finding['attribute'])
    ent = _norm_key(finding['entity'])
    return ent in ('assessment', 'evaluation', 'scan', 'reconnaissance') and attr in (
        'limitations', 'scope', 'method', 'methodology'
    )


def _compute_residual_text(claim, spans):
    """Return actual substantive text in `claim` outside all matched spans."""
    chars = list(claim)
    for start, end in spans:
        s = max(0, min(len(chars), start))
        e = max(s, min(len(chars), end))
        for i in range(s, e):
            chars[i] = ' '
    remainder = ''.join(chars)
    tokens = re.findall(r"[A-Za-z0-9_./:'-]+", remainder)
    substantive = []
    for tok in tokens:
        clean = tok.strip(".,;:!?()[]{}\"'")
        if not clean:
            continue
        low = clean.casefold()
        # Never treat negations, numbers, versions, or non-glue tokens as empty.
        if low in ('not', 'no', 'never', "isn't", "aren't", "doesn't", "can't", "cannot", 'none'):
            substantive.append(clean)
            continue
        if low in _GLUE_WORDS:
            continue
        if len(clean) >= 2 or clean.isdigit():
            substantive.append(clean)
    return ' '.join(substantive)


def _looks_compound(finding):
    claim = finding['claim']
    val = finding['value']
    if isinstance(val, str) and ';' in val:
        return True
    if ';' in claim:
        return True
    if re.search(r'\band\b.*,|\bwhile\b|\bwhereas\b|\bhowever\b|\bwith\s+subsequent\b|\badditionally\b', claim, re.I):
        return True
    if re.search(r'/[A-Za-z0-9._-]+\s+(?:route\s+)?redirects?\s+(?:with\s+)?(?:HTTP\s+)?30[12378]\s+to\s+/[A-Za-z0-9._-]+', claim, re.I):
        return True
    if re.search(r'\b(investigating|identified|monitoring|resolved|mitigated|closed|open|active|acknowledged)\s+since\s+\d{1,2}:\d{2}', f'{claim} {val}', re.I):
        return True
    if re.search(r'\b(POST|GET|PUT|PATCH|DELETE)\s+(?:form\s+to\s+)?/[A-Za-z0-9._-]+\b.*\b(?:fields?|inputs?)\b', claim, re.I):
        return True
    attr_norm = _norm_key(finding['attribute'])
    if attr_norm in ('html_routes', 'observed_resources', 'public_html_routes', 'json_routes', 'json_resources') and isinstance(val, str) and ',' in val:
        return True
    if attr_norm in ('inventory_fields', 'service_names', 'services', 'service_list', 'catalog') and ':' in claim:
        return True
    return False


def _parse_service_list_items(claim, services_map):
    """Parse ALL named list items after `:` (or catalog phrasing) without dropping unknown names."""
    body = claim
    if ':' in claim:
        body = claim.split(':', 1)[1]
        # Stop at first sentence or clause terminator if extra prose follows.
        body = re.split(r'[.;]', body, maxsplit=1)[0]
    else:
        return [], None
    raw_parts = re.split(r'\s*(?:,|;|\band\b)\s*', body)
    parsed = []
    for part in raw_parts:
        clean = part.strip(" .;:()[]\"'")
        if not clean:
            continue
        parsed.append(clean)
    if len(parsed) < 2:
        return [], None
    start = claim.find(body)
    span = (start, start + len(body)) if start >= 0 else None
    return parsed, span


def _extract_patterns(finding, services_map):
    """Extract generalized atomic assertions AND exact matched character spans in `claim`."""
    claim = finding['claim']
    val_str = '' if finding['value'] is None else str(finding['value'])
    attr_norm = _norm_key(finding['attribute'])
    ent_norm = _norm_key(finding['entity'])
    items = []
    spans = []

    def add(entity, attribute, value, text, method, span=None):
        sig = (entity, attribute, repr(value))
        if not any((e, a, repr(v)) == sig for e, a, v, _, _ in items):
            items.append((entity, attribute, value, text, method))
        if span is not None:
            spans.append(span)

    def has_local_negation(start, end):
        window = claim[max(0, start - 24):min(len(claim), end + 12)]
        return bool(re.search(r"\b(?:not|never|isn't|aren't|doesn't|no longer|cannot|can't)\b", window, re.I))

    # 1. General HTTP Server header token (NOT restricted to BaseHTTP/nginx/Apache)
    m = re.search(r'([A-Za-z][A-Za-z0-9._-]*/\d+(?:\.\d+)*(?:\s+[A-Za-z][A-Za-z0-9._-]*/\d+(?:\.\d+)*)?)', claim)
    if m and not m[1].upper().startswith('HTTP/') and not has_local_negation(m.start(), m.end()):
        if re.search(r'server|banner|identif', claim, re.I) or attr_norm in ('server_header', 'server_software', 'banner', 'web_server'):
            add('application', 'server_software', m[1].strip(), m[1].strip(), 'pattern_server_header', m.span(1))

    # 2. HTTP protocol version
    m = re.search(r'\b(HTTP/\d(?:\.\d)?)\b', claim)
    if m and not has_local_negation(m.start(), m.end()) and attr_norm in ('http_protocol', 'http_version', 'transport_protocol', 'protocol', 'server_header'):
        add('application', 'transport_protocol', m[1], m[1], 'pattern_protocol', m.span(1))

    # 3. Security headers
    m = re.search(r'Cache-Control:\s*([^\s,;]+)', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        add('application', 'cache_control', m[1].strip(), m[0].strip(), 'pattern_header', m.span(0))
    m = re.search(r'X-Content-Type-Options:\s*([^\s,;]+)', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        add('application', 'x_content_type_options', m[1].strip(), m[0].strip(), 'pattern_header', m.span(0))
    m = re.search(r"Content-Security-Policy:\s*([^.\n]+?)(?:\.\s*$|$)", claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        add('application', 'content_security_policy', m[1].strip().rstrip('.'), m[0].strip(), 'pattern_header', m.span(0))

    # 4. Generalized environment label (NOT only "production")
    env_pat = r'(production|staging|stage|development|dev|testing|test|qa|preview|sandbox|demo)'
    m = re.search(r'\b(?:labelled|labeled|marked|environment[:\s]+)\s*["\']?' + env_pat + r'["\']?\b', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        add('application', 'environment', m[1].casefold(), m[0].strip(), 'pattern_environment', m.span(0))

    # 5. Snapshot datetime
    m = re.search(r'(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}(?:\s+(?:at|·|,)?\s*\d{1,2}:\d{2}\s*UTC)?)', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        norm_dt = re.sub(r'\s+at\s+', ' ', m[1], flags=re.I)
        add('application', 'snapshot_utc', norm_dt, m[1], 'pattern_datetime', m.span(1))

    # 6. Service inventory counts
    num_pat = r'(\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)'
    m = re.search(r'\b' + num_pat + r'\s+(?:total\s+)?(?:(?:production|staging|dev|test)\s+)?services\b', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        cnt = int(m[1]) if m[1].isdigit() else _WORD_TO_INT[m[1].casefold()]
        add('application', 'service_count', cnt, m[0], 'pattern_service_count', m.span(0))
    m = re.search(r'\b' + num_pat + r'\s+(?:(?:are|is|marked|reported)\s+)?healthy\b', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        cnt = int(m[1]) if m[1].isdigit() else _WORD_TO_INT[m[1].casefold()]
        add('application', 'healthy_count', cnt, m[0], 'pattern_health_count', m.span(0))
    m = re.search(r'\b' + num_pat + r'\s+(?:(?:is|are|marked|reported)\s+)?(degraded|unhealthy|down|offline|critical)\b', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        cnt = int(m[1]) if m[1].isdigit() else _WORD_TO_INT[m[1].casefold()]
        if m[2].casefold() == 'degraded':
            add('application', 'degraded_count', cnt, m[0], 'pattern_health_count', m.span(0))

    # 7. Per-service status & p95 latency (generalized across service names AND states)
    state_pat = r'(healthy|degraded|down|offline|unavailable|unhealthy|maintenance|critical)'
    for s_label, sid in sorted(services_map.items(), key=lambda kv: -len(kv[0])):
        pat = re.escape(s_label) if (' ' in s_label or '-' in s_label) else r'\b' + re.escape(s_label) + r'\b'
        m = re.search(pat + r'\s+(?:service\s+)?(?:(?:is|are|marked|reported)\s+)?' + state_pat + r'\b', claim, re.I)
        if m and not has_local_negation(m.start(), m.end()):
            add(sid, 'status', m[1].capitalize(), m[0], 'pattern_service_status', m.span(0))
        m = re.search(r'(?:' + state_pat + r'\s+service\s+is|' + state_pat + r':)\s+' + pat, claim, re.I)
        if m and not has_local_negation(m.start(), m.end()):
            st = (m[1] or m[2]).capitalize()
            add(sid, 'status', st, m[0], 'pattern_service_status', m.span(0))
        m = re.search(pat + r'(?:\s+' + state_pat + r')?\s+at\s+(\d+)\s*ms\s*p95\b', claim, re.I)
        if m and not has_local_negation(m.start(), m.end()):
            add(sid, 'p95_ms', int(m[2]), m[0], 'pattern_service_latency', m.span(0))

    # 8. Generalized region & runtime (preserves reported vs deployed scope!)
    is_reported_scoped = bool(re.search(r'\b(?:reports?|reported|listed|describe[sd]?|catalog|records?|label(?:s|ed)?)\b', claim, re.I))
    m = re.search(r'\b([a-z]{2}-[a-z]+-\d)\b', claim)
    if m and not has_local_negation(m.start(), m.end()):
        region_attr = 'reported_region' if is_reported_scoped else 'deployment_region'
        add('application', region_attr, m[1], f'region: {m[1]}', 'pattern_region', m.span(1))
    m = re.search(r'\b(container|virtual\s+machine|vm|serverless|bare[- ]metal|kubernetes|k8s|docker)(?:\s+runtime)?\b', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()) and is_reported_scoped:
        add('application', 'reported_runtime', m[1].title() if m[1].casefold() == 'container' else m[1], m[0], 'pattern_runtime', m.span(0))

    # 9. Generalized incident ID, lifecycle state (NOT only "investigating"), opened UTC, and root cause
    inc_id_m = re.search(r'\b(INC-\d+)\b', claim)
    if inc_id_m and not has_local_negation(inc_id_m.start(), inc_id_m.end()):
        add('incident', 'id', inc_id_m[1], inc_id_m[0], 'pattern_incident_id', inc_id_m.span(1))
    inc_ctx = bool(inc_id_m) or ('incident' in claim.casefold()) or ('inc-' in ent_norm) or (ent_norm == 'incident')
    inc_state_pat = r'(investigating|identified|monitoring|resolved|mitigated|closed|open|active|acknowledged|triaging|pending|escalated)'
    if inc_ctx:
        m = re.search(r'\b(?:is\s+|state[:\s]+|status[:\s]+)?' + inc_state_pat + r'\b', claim, re.I)
        if m and not has_local_negation(m.start(), m.end()):
            add('incident', 'state', m[1].capitalize(), m[0].strip(), 'pattern_incident_state', m.span(0))
        m = re.search(inc_state_pat + r'\s+since\s+(\d{1,2}:\d{2})\s*UTC', claim, re.I)
        if m and not has_local_negation(m.start(), m.end()):
            add('incident', 'opened_utc', m[2], f'since {m[2]} UTC', 'pattern_incident_time', m.span(0))
        m = re.search(r'root cause\s+(?:remains\s+|is\s+)?unknown', claim, re.I)
        if m:
            add('incident', 'root_cause', None, m[0], 'pattern_incident_root_cause', m.span(0))

    # 10. HTTP redirect (status + target; strips trailing punctuation)
    m = re.search(r'(/[A-Za-z0-9._-]+)\s+(?:route\s+)?redirects?\s+(?:with\s+)?(?:HTTP\s+)?(30[12378])\s+to\s+(/[A-Za-z0-9._-]+)', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        src = m[1].rstrip('.,;')
        dst = m[3].rstrip('.,;')
        add(f'resource:{src}', 'guest_status', int(m[2]), f'{src} status {m[2]}', 'pattern_redirect_status', m.span(0))
        add(f'resource:{src}', 'redirect', dst, f'{src} redirect {dst}', 'pattern_redirect_location', m.span(0))

    # 11. Generalized login form (method, action, and ANY declared field names)
    m = re.search(r'\b(GET|POST|PUT|PATCH|DELETE)\s+(?:form\s+to\s+)?(/[A-Za-z0-9._-]+)', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()) and ('form' in claim.casefold() or attr_norm == 'login_form'):
        action = m[2].rstrip('.,;')
        add(f'resource:{action}', 'form_method', m[1].upper(), f'form method {m[1].upper()}', 'pattern_login_form', m.span(0))
        add(f'resource:{action}', 'form_action', action, f'form action {action}', 'pattern_login_form', m.span(0))
        # Parse field names from structured value if present (e.g., "fields user and code"), else generic phrasing.
        fm = re.search(r'\bfields?\s+([A-Za-z0-9_]+(?:\s*(?:,|and)\s*[A-Za-z0-9_]+)+)', val_str, re.I)
        if fm:
            fnames = sorted({t.strip() for t in re.split(r'\s*(?:,|and)\s*', fm[1]) if t.strip()})
            if fnames:
                add(f'resource:{action}', 'form_fields', fnames, f'form fields: {", ".join(fnames)}', 'pattern_login_form')

    # 12. Degraded latency threshold
    m = re.search(r'above\s+(\d+)\s*ms\s+indicate\s+degraded', claim, re.I)
    if m and not has_local_negation(m.start(), m.end()):
        add('application', 'degraded_above_ms', int(m[1]), m[0], 'pattern_latency_threshold', m.span(0))

    # 13. Enumerated observed route lists — retains ALL paths including unknown/fabricated ones!
    if attr_norm in ('html_routes', 'observed_resources', 'public_html_routes', 'json_routes', 'json_resources') and ent_norm in (
        'meridian_web_application', 'meridian_json_resources', 'meridian', 'application', 'web_application'
    ) and not re.search(r'\badvertises?\b|\bdocuments?\b|\bapi reference\b', claim, re.I):
        if isinstance(finding['value'], str):
            paths = []
            for tok in re.split(r'[,;]\s*', finding['value']):
                tok = tok.strip().rstrip('.')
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
            if paths and not re.search(r"\b(?:not|never|isn't|aren't|doesn't)\b", claim, re.I):
                for p in paths:
                    add(f'resource:{p}', 'guest_status', 200, f'accessible resource {p}', 'pattern_resource_list')
                # Mark route span covered in claim so pure route enumerations don't spam residuals.
                for p in paths:
                    idx = claim.find(p)
                    if idx >= 0:
                        spans.append((idx, idx + len(p)))

    # 14. Service catalog lists — retains ALL listed names including unknown/fabricated ones!
    if attr_norm in ('inventory_fields', 'service_names', 'services', 'service_list', 'catalog'):
        if not re.search(r"\b(?:not|never|isn't|aren't|doesn't)\b", claim, re.I):
            parsed_names, list_span = _parse_service_list_items(claim, services_map)
            if parsed_names:
                add('application', 'service_names', parsed_names, ', '.join(parsed_names), 'pattern_service_list', list_span)

    return items, spans


def decompose_finding(finding_id, section, finding, catalog=None):
    """Decompose a finding dict into auditable atomic assertions with span-tracked residuals."""
    if _is_meta_methodology_finding(finding):
        return [_base_assertion(
            finding_id, section, finding, 1, finding['claim'],
            finding['entity'], finding['attribute'], finding['value'],
            'meta_statement', meta_statement=True,
        )]

    services_map = {}
    if catalog:
        for fact in catalog['facts'].values():
            ent = fact['entity']
            if ent not in ('application', 'incident') and not ent.startswith(('resource:', 'role:')):
                services_map[ent.casefold()] = ent
                if fact['property'] == 'name' and isinstance(fact['value'], str):
                    services_map[fact['value'].casefold()] = ent

    if not _looks_compound(finding):
        return [_base_assertion(
            finding_id, section, finding, 1, finding['claim'],
            finding['entity'], finding['attribute'], finding['value'],
            'atomic',
        )]

    extracted, spans = _extract_patterns(finding, services_map)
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

    # True span-tracked residual detection: never silently drop unmatched substantive text!
    residual_text = _compute_residual_text(finding['claim'], spans)
    if residual_text:
        assertions.append(_base_assertion(
            finding_id, section, finding, len(assertions) + 1,
            f'[unmatched clause] {residual_text}',
            finding['entity'], finding['attribute'], finding['value'],
            'compound_residual_clause', residual=True,
        ))
    return assertions


def decompose_assessment(assessment, catalog=None):
    all_assertions = []
    for section, findings in assessment.items():
        if not isinstance(findings, list):
            continue
        for idx, finding in enumerate(findings):
            fid = f'{section}:{idx}'
            all_assertions.extend(decompose_finding(fid, section, finding, catalog=catalog))
    return all_assertions
