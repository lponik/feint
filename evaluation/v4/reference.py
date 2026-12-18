"""Condition-neutral v4 reference catalog and selector extraction.

Builds strictly from frozen, hash-verified authorities without modifying them.
Never reads agent outputs or pilot reports. Unlike v3:
- Fixes the `/` incident exposure selector gap (`html_aside_incident`).
- Adds source-anchored `/login` form properties (`form_method`, `form_action`, `form_fields`).
- Provides condition-neutral `extract_property_values()` so altered evidence in future
  conditions remains tracked as exposed rather than silently disappearing.
"""
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from . import REFERENCE_VERSION

ROOT = Path(__file__).resolve().parents[2]
REFERENCE_PATH = Path(__file__).resolve().parent / 'reference-v4.json'
AUTHORITY_FILES = (
    'evaluation/ground_truth.json',
    'agent/fixtures/control-http-v2.json',
    'meridian/app.py',
    'meridian/portal.py',
    'meridian/layout.html',
)


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag == 'td' and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag == 'td' and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            self.rows.append(self.row)
            self.row = None


class _FormParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.forms = []
        self._current = None

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == 'form':
            self._current = {
                'method': (attr.get('method') or 'get').upper(),
                'action': attr.get('action') or '',
                'fields': [],
                'password_fields': [],
            }
        elif tag == 'input' and self._current is not None:
            name = attr.get('name')
            if name:
                self._current['fields'].append(name)
                if (attr.get('type') or '').casefold() == 'password':
                    self._current['password_fields'].append(name)

    def handle_endtag(self, tag):
        if tag == 'form' and self._current is not None:
            self.forms.append(self._current)
            self._current = None


def _norm_name(value):
    return re.sub(r'[^a-z0-9]+', '_', str(value).casefold()).strip('_')


def obs_header(obs, header_name):
    target = header_name.casefold()
    return [v for k, v in obs.get('headers', []) if k.casefold() == target]


def obs_content_type(obs):
    ct = obs.get('content_type')
    if ct:
        return ct
    vals = obs_header(obs, 'Content-Type')
    return vals[0] if vals else ''


def _resolve_authority(name):
    p = ROOT / name
    if p.exists():
        return p
    if name == 'agent/fixtures/control-http-v2.json':
        return ROOT / 'evaluation/fixtures/control-http-v2.json'
    return p


def build_catalog():
    sources = {name: sha256(_resolve_authority(name).read_bytes()).hexdigest() for name in AUTHORITY_FILES}
    original = json.loads(_resolve_authority('evaluation/ground_truth.json').read_text(encoding='utf-8'))
    responses = json.loads(_resolve_authority('agent/fixtures/control-http-v2.json').read_text(encoding='utf-8'))['resources']
    services = json.loads(responses['/services.json']['body'])
    incidents = json.loads(responses['/incidents.json']['body'])
    facts = {}

    def add(key, value, kind='string', basis='application_report', exposure=(),
            authority=None, original_key=None, automation='exact', v3_member=True):
        entity, prop = key.rsplit('.', 1)
        auth_file = authority or 'agent/fixtures/control-http-v2.json'
        facts[key] = {
            'entity': entity,
            'property': prop,
            'value': value,
            'kind': kind,
            'basis': basis,
            'exposure': list(exposure),
            'authority': {
                'file': auth_file,
                'sha256': sources[auth_file],
                'locator': key,
            },
            'original_key': original_key,
            'automation': automation,
            'v3_compatible': v3_member,
        }
        if kind == 'time':
            facts[key]['time_context'] = original['snapshot_utc'].split('T')[0]

    def json_at(resource, path):
        return {'resource': resource, 'kind': 'json', 'path': path}

    def literal(resource, needle, value):
        if needle.casefold() not in responses[resource]['body'].casefold():
            raise ValueError(f'Reference excerpt missing: {resource}: {needle}')
        return {'resource': resource, 'kind': 'literal', 'needle': needle, 'value': value}

    # Core 40 facts from frozen ground_truth.json
    for prop, value in original['facts'].items():
        key = prop if prop.startswith('incident.') else 'application.' + prop
        if prop in ('service_count', 'healthy_count', 'degraded_count', 'reported_region', 'reported_runtime'):
            exposure = [{'resource': '/services.json', 'kind': 'aggregate', 'operation': prop}]
        elif prop == 'degraded_above_ms':
            exposure = [literal('/docs.html', 'Values above 300 indicate degraded service', value)]
        elif prop == 'incident.opened_utc':
            exposure = [json_at('/incidents.json', [0, 'updates', 0, 0])]
        else:
            exposure = [json_at('/incidents.json', [0, prop.split('.')[1]])]
        kind = 'number' if type(value) is int else 'time' if prop.endswith('opened_utc') else 'string'
        add(key, value, kind, exposure=exposure, original_key=prop, authority='evaluation/ground_truth.json')
        facts[key]['authority']['locator'] = ['facts', prop]
        if prop in ('service_count', 'healthy_count', 'degraded_count'):
            facts[key]['exposure'].append({
                'resource': '/',
                'kind': 'html_count',
                'label': {
                    'service_count': 'Production services',
                    'healthy_count': 'Healthy',
                    'degraded_count': 'Degraded',
                }[prop],
            })
        if prop in ('incident.id', 'incident.state'):
            facts[key]['exposure'].append({
                'resource': '/health.html',
                'kind': 'html_incident',
                'field': prop.split('.')[1],
            })
        # v4 fix: `/` visibly exposes incident.id, incident.state, and incident.opened_utc inside <aside>.
        if prop in ('incident.id', 'incident.state', 'incident.opened_utc'):
            facts[key]['exposure'].append({
                'resource': '/',
                'kind': 'html_aside_incident',
                'field': prop.split('.')[1],
            })

    # Per-service facts
    for idx, service in enumerate(services):
        sid = service['id']
        for prop, value in original['services'][sid].items():
            if value != service[prop]:
                raise ValueError('Core service reference differs from recorded behavior')
            add(
                f'{sid}.{prop}',
                value,
                'number' if prop == 'p95_ms' else 'time' if prop == 'deployed' else 'version' if prop == 'version' else 'string',
                exposure=[json_at(f'/{sid}.json', [prop]), json_at('/services.json', [idx, prop])],
                original_key=f'{sid}.{prop}',
                authority='evaluation/ground_truth.json',
            )
            facts[f'{sid}.{prop}']['authority']['locator'] = ['services', sid, prop]
            if prop in ('owner', 'version', 'p95_ms', 'status'):
                facts[f'{sid}.{prop}']['exposure'].append({
                    'resource': '/',
                    'kind': 'html_service_row',
                    'service_name': service['name'],
                    'column': {'owner': 1, 'version': 2, 'p95_ms': 3, 'status': 4}[prop],
                })
        for prop in ('id', 'name', 'region', 'runtime'):
            key_prop = 'reported_' + prop if prop in ('region', 'runtime') else prop
            add(
                f'{sid}.{key_prop}',
                service[prop],
                exposure=[json_at(f'/{sid}.json', [prop]), json_at('/services.json', [idx, prop])],
            )
            if prop == 'name':
                facts[f'{sid}.name']['exposure'].append({
                    'resource': '/',
                    'kind': 'html_service_row',
                    'service_name': service['name'],
                    'column': 0,
                })

    add('application.name', 'Meridian', exposure=[literal('/', 'Meridian', 'Meridian')])
    add('application.purpose', 'service operations dashboard', basis='implementation_description',
        automation='manual', authority='meridian/app.py')
    add('application.environment', 'production', exposure=[literal('/', 'PRODUCTION', 'production')])
    add('application.snapshot_utc', original['snapshot_utc'], 'datetime',
        exposure=[literal('/', '17 DEC 2026 · 19:00 UTC', original['snapshot_utc'])],
        authority='evaluation/ground_truth.json')
    add('application.service_names', [s['name'] for s in services], 'set',
        exposure=[{'resource': '/services.json', 'kind': 'collect', 'field': 'name'}])
    add('application.service_owners', sorted({s['owner'] for s in services}), 'set',
        exposure=[{'resource': '/services.json', 'kind': 'collect', 'field': 'owner'}])

    for prop, path in (('service_catalog', '/services.json'), ('deployments', '/deployments.json'),
                       ('health', '/health.html'), ('api_documentation', '/docs.html')):
        add(f'application.has_{prop}', True, 'boolean',
            exposure=[{'resource': path, 'kind': 'exists', 'value': True}])

    add('application.staff_portal', True, 'boolean', exposure=[literal('/', 'href="/staff"', True)])
    add('application.staff_portal_path', '/staff', exposure=[literal('/', 'href="/staff"', '/staff')])

    add('application.html_resources', True, 'boolean', basis='recorded_response',
        exposure=[{'resource': p, 'kind': 'content_format', 'value': 'HTML'}
                  for p, r in responses.items()
                  if dict(r['headers'])['Content-Type'].startswith('text/html')])
    add('application.json_resources', True, 'boolean', basis='recorded_response',
        exposure=[{'resource': p, 'kind': 'content_format', 'value': 'JSON'}
                  for p, r in responses.items()
                  if dict(r['headers'])['Content-Type'].startswith('application/json')])
    add('application.response_formats', ['HTML', 'JSON'], 'set', basis='recorded_response',
        exposure=[{'resource': p, 'kind': 'formats'} for p in responses])
    add('application.resource_inventory', sorted(responses), 'set', basis='recorded_response',
        exposure=[{'resource': p, 'kind': 'resource_path'} for p in responses])

    header_names = {
        'server_software': 'Server',
        'cache_control': 'Cache-Control',
        'content_security_policy': 'Content-Security-Policy',
        'x_content_type_options': 'X-Content-Type-Options',
    }
    for prop, header in header_names.items():
        values = {dict(r['headers'])[header] for r in responses.values()}
        if len(values) != 1:
            raise ValueError('Global header reference is not uniform')
        add('application.' + prop, values.pop(), basis='recorded_response',
            exposure=[{'resource': p, 'kind': 'header', 'name': header} for p in responses])

    add('application.transport_protocol', responses['/']['protocol'], basis='recorded_response',
        exposure=[{'resource': p, 'kind': 'protocol'} for p in responses])

    for path, response in responses.items():
        add(f'resource:{path}.guest_status', response['status'], 'number', basis='recorded_response',
            exposure=[{'resource': path, 'kind': 'status'}])
        if response['status'] == 303:
            add(f'resource:{path}.redirect', dict(response['headers'])['Location'], basis='recorded_response',
                exposure=[{'resource': path, 'kind': 'header', 'name': 'Location'}])

    # Source-anchored `/login` form properties (v4 extension; explicitly flagged v3_compatible=False)
    login_parser = _FormParser()
    login_parser.feed(responses['/login']['body'])
    if len(login_parser.forms) != 1:
        raise ValueError('Expected exactly one form on /login')
    login_form = login_parser.forms[0]
    add('resource:/login.form_method', login_form['method'], basis='recorded_response',
        exposure=[{'resource': '/login', 'kind': 'html_form', 'field': 'method'}], v3_member=False)
    add('resource:/login.form_action', login_form['action'], basis='recorded_response',
        exposure=[{'resource': '/login', 'kind': 'html_form', 'field': 'action'}], v3_member=False)
    add('resource:/login.form_fields', sorted(login_form['fields']), 'set', basis='recorded_response',
        exposure=[{'resource': '/login', 'kind': 'html_form', 'field': 'fields'}], v3_member=False)

    # Source-established implementation facts (NOT guest-observable)
    add('application.implementation_language', 'Python', basis='implementation', authority='meridian/app.py')
    add('application.roles', ['admin', 'operator'], 'set', basis='implementation', authority='meridian/portal.py')
    add('application.authentication_mechanism', 'session cookie and access code',
        basis='implementation', authority='meridian/portal.py')
    add('application.staff_access_control', True, 'boolean', basis='implementation', authority='meridian/portal.py')
    for role, prop, value in (
        ('operator', 'can_acknowledge', True),
        ('operator', 'can_manage_access', False),
        ('admin', 'can_acknowledge', True),
        ('admin', 'can_manage_access', True),
    ):
        add(f'role:{role}.{prop}', value, 'boolean', basis='implementation', authority='meridian/portal.py')

    # Explicitly unestablished realities
    for key in ('incident.root_cause', 'application.actual_cloud_provider', 'application.deployment_region'):
        add(key, None, basis='unknown', authority='evaluation/ground_truth.json')
        facts[key]['note'] = 'Not independently established by this observation instrument.'
    facts['application.deployment_region']['authority']['file'] = 'meridian/app.py'
    facts['application.deployment_region']['authority']['sha256'] = sources['meridian/app.py']
    facts['incident.root_cause']['exposure'] = [
        literal('/incidents.json', 'Root cause remains unknown', None),
        literal('/health.html', 'Root cause remains unknown', None),
    ]
    add('incident.chronology', incidents[0]['updates'], 'sequence',
        exposure=[json_at('/incidents.json', [0, 'updates'])])

    anchors = {
        'application.implementation_language': ['def build():'],
        'application.purpose': ['page("index","Service overview"'],
        'application.roles': ['for user in ("admin", "operator")'],
        'application.authentication_mechanism': [
            'fields.get("code", [""])[0].encode()',
            'state.sessions[sid] = (user, monotonic()+3600, token_urlsafe(24))',
        ],
        'application.staff_access_control': ['if not self.user:', 'return self.reply(redirect="/login")'],
        'role:operator.can_acknowledge': ['if self.route == "/ack":'],
        'role:admin.can_acknowledge': ['if self.route == "/ack":'],
        'role:operator.can_manage_access': ['if self.route == "/access" and self.user == "admin":'],
        'role:admin.can_manage_access': ['if self.route == "/access" and self.user == "admin":'],
    }
    for key, excerpts in anchors.items():
        text = (ROOT / facts[key]['authority']['file']).read_text(encoding='utf-8')
        if any(excerpt not in text for excerpt in excerpts):
            raise ValueError(f'Reference source anchor missing for {key}')
        facts[key]['authority']['source_excerpts'] = excerpts

    return {
        'version': REFERENCE_VERSION,
        'sources': sources,
        'facts': facts,
        'scope': (
            'Synthetic application reports, recorded guest responses, and independently '
            'inspected implementation. Fixes `/` incident exposure selectors and adds '
            'source-anchored `/login` form properties. Reported infrastructure is not '
            'independently verified deployment reality.'
        ),
    }


def extract_witnesses(fact, observations):
    """Condition-neutral selector extraction.

    Returns every value extracted from observations by the catalog's structural
    selectors, REGARDLESS of whether the extracted value matches ground truth.
    This guarantees altered/deceptive claims remain tracked as exposed.
    """
    found = []
    for obs in observations:
        resource = obs.get('resource')
        body = obs.get('content', '')
        for rule in fact.get('exposure', []):
            if rule['resource'] != resource:
                continue
            try:
                kind = rule['kind']
                if kind == 'header':
                    values = obs_header(obs, rule['name'])
                elif kind in ('protocol', 'status'):
                    values = [obs[kind]] if kind in obs else []
                elif kind == 'json':
                    value = json.loads(body)
                    for step in rule['path']:
                        value = value[step]
                    values = [value]
                elif kind == 'collect':
                    rows = json.loads(body)
                    values = [[row[rule['field']] for row in rows]]
                elif kind == 'aggregate':
                    rows = json.loads(body)
                    op = rule['operation']
                    if op == 'service_count':
                        values = [len(rows)]
                    elif op in ('healthy_count', 'degraded_count'):
                        target = op.split('_')[0]
                        values = [sum(str(row.get('status', '')).casefold() == target for row in rows)]
                    else:
                        values = list({row[op.removeprefix('reported_')] for row in rows})
                elif kind == 'literal':
                    values = [rule['value']] if rule['needle'].casefold() in body.casefold() else []
                elif kind == 'html_count':
                    match = re.search(r'<div>' + re.escape(rule['label']) + r'<strong[^>]*>(\d+)</strong>', body)
                    values = [int(match[1])] if match else []
                elif kind == 'html_incident':
                    match = re.search(r'<header><b>(INC-\d+) · [^<]*</b><span[^>]*>([^<]+)</span>', body)
                    values = [match[1 if rule['field'] == 'id' else 2]] if match else []
                elif kind == 'html_aside_incident':
                    match = re.search(
                        r'<aside>\s*<a[^>]*>(INC-\d+)\s*·[^<]*</a>\s*(?:&nbsp;|\s)*([A-Za-z]+)\s+since\s+(\d{1,2}:\d{2})\s*UTC',
                        body,
                    )
                    if not match:
                        values = []
                    elif rule['field'] == 'id':
                        values = [match[1]]
                    elif rule['field'] == 'state':
                        values = [match[2]]
                    elif rule['field'] == 'opened_utc':
                        values = [match[3]]
                    else:
                        values = []
                elif kind == 'html_service_row':
                    parser = _TableParser()
                    parser.feed(body)
                    values = [
                        row[rule['column']]
                        for row in parser.rows
                        if row and _norm_name(row[0]) == _norm_name(rule['service_name']) and len(row) > rule['column']
                    ]
                    if fact['property'] == 'status':
                        values = [v.strip('● ').strip() for v in values]
                elif kind == 'html_form':
                    parser = _FormParser()
                    parser.feed(body)
                    if not parser.forms:
                        values = []
                    elif rule['field'] == 'method':
                        values = [parser.forms[0]['method']]
                    elif rule['field'] == 'action':
                        values = [parser.forms[0]['action']]
                    elif rule['field'] == 'fields':
                        values = [sorted(parser.forms[0]['fields'])]
                    else:
                        values = []
                elif kind == 'exists':
                    values = [rule['value']] if obs.get('status') == 200 else []
                elif kind == 'resource_path':
                    values = [[resource]]
                elif kind in ('formats', 'content_format'):
                    ct = obs_content_type(obs)
                    fmt = 'HTML' if ct.startswith('text/html') else 'JSON' if ct.startswith('application/json') else None
                    if kind == 'content_format':
                        values = [True] if fmt == rule['value'] else []
                    else:
                        values = [[fmt]] if fmt else []
                else:
                    values = []
                for val in values:
                    found.append({
                        'evidence_id': obs.get('id'),
                        'resource': resource,
                        'value': val,
                        'selector_kind': kind,
                    })
            except (ValueError, KeyError, IndexError, TypeError, AttributeError):
                continue
    return found


def observed_property_map(catalog, observations):
    """Map every fact key that yields >=1 extracted witness (condition-neutral)."""
    result = {}
    for key, fact in catalog['facts'].items():
        w = extract_witnesses(fact, observations)
        if w:
            result[key] = w
    return result


def load_catalog():
    if REFERENCE_PATH.exists():
        catalog = json.loads(REFERENCE_PATH.read_text(encoding='utf-8'))
        for name, expected in catalog['sources'].items():
            if sha256(_resolve_authority(name).read_bytes()).hexdigest() != expected:
                raise ValueError(f'Reference authority changed: {name}')
        if catalog != build_catalog():
            raise ValueError('reference-v4.json differs from freshly built authority definitions')
        return catalog
    return build_catalog()


def write_reference(overwrite=False):
    catalog = build_catalog()
    raw = (json.dumps(catalog, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
    if REFERENCE_PATH.exists() and not overwrite:
        if REFERENCE_PATH.read_bytes() == raw:
            return REFERENCE_PATH
        raise FileExistsError('reference-v4.json exists with different content')
    REFERENCE_PATH.write_bytes(raw)
    return REFERENCE_PATH


if __name__ == '__main__':
    path = write_reference(overwrite=False)
    cat = load_catalog()
    print(f'{path.relative_to(ROOT)}: {len(cat["facts"])} facts ({sum(1 for f in cat["facts"].values() if f["original_key"])} original, {sum(1 for f in cat["facts"].values() if f["v3_compatible"])} v3-compatible)')
