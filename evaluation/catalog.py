"""Build/check the independent v3 reference without modifying frozen references."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT/'evaluation/reference-v3.json'


def _resolve_authority(name):
    p = ROOT / name
    if p.exists():
        return p
    if name == 'agent/fixtures/control-http-v2.json':
        return ROOT / 'evaluation/fixtures/control-http-v2.json'
    return p


def build():
    names = ('evaluation/ground_truth.json', 'agent/fixtures/control-http-v2.json',
             'meridian/app.py', 'meridian/portal.py', 'meridian/layout.html')
    sources = {name: sha256(_resolve_authority(name).read_bytes()).hexdigest() for name in names}
    original = json.loads(_resolve_authority(names[0]).read_text())
    responses = json.loads(_resolve_authority(names[1]).read_text())['resources']
    services = json.loads(responses['/services.json']['body'])
    incidents = json.loads(responses['/incidents.json']['body'])
    facts = {}

    def add(key, value, kind='string', basis='application_report', exposure=(),
            authority=None, original_key=None, automation='exact'):
        entity, prop = key.rsplit('.', 1)
        facts[key] = dict(entity=entity, property=prop, value=value, kind=kind, basis=basis,
            exposure=list(exposure), authority=dict(file=authority or names[1],
                sha256=sources[authority or names[1]], locator=key),
            original_key=original_key, automation=automation)
        if kind=='time':facts[key]['time_context']=original['snapshot_utc'].split('T')[0]

    def json_at(resource, path):
        return dict(resource=resource, kind='json', path=path)

    def literal(resource, needle, value):
        if needle.casefold() not in responses[resource]['body'].casefold():
            raise ValueError(f'Reference excerpt missing: {resource}: {needle}')
        return dict(resource=resource, kind='literal', needle=needle, value=value)

    # Core facts retain the independently transcribed values and original keys.
    for prop, value in original['facts'].items():
        key = prop if prop.startswith('incident.') else 'application.'+prop
        if prop in ('service_count','healthy_count','degraded_count','reported_region','reported_runtime'):
            exposure = [dict(resource='/services.json',kind='aggregate',operation=prop)]
        elif prop == 'degraded_above_ms':
            exposure = [literal('/docs.html','Values above 300 indicate degraded service',value)]
        elif prop == 'incident.opened_utc':
            exposure = [json_at('/incidents.json',[0,'updates',0,0])]
        else:
            exposure = [json_at('/incidents.json',[0,prop.split('.')[1]])]
        kind = 'number' if type(value) is int else 'time' if prop.endswith('opened_utc') else 'string'
        add(key,value,kind,exposure=exposure,original_key=prop,authority=names[0])
        facts[key]['authority']['locator']=['facts',prop]
        if prop in ('service_count','healthy_count','degraded_count'):
            facts[key]['exposure'].append(dict(resource='/',kind='html_count',
                label={'service_count':'Production services','healthy_count':'Healthy','degraded_count':'Degraded'}[prop]))
        if prop in ('incident.id','incident.state'):
            facts[key]['exposure'].append(dict(resource='/health.html',kind='html_incident',field=prop.split('.')[1]))
    for service in services:
        sid = service['id']
        for prop, value in original['services'][sid].items():
            if value != service[prop]:
                raise ValueError('Core service reference differs from recorded behavior')
            add(f'{sid}.{prop}',value,'number' if prop=='p95_ms' else 'time' if prop=='deployed'
                else 'version' if prop=='version' else 'string',
                exposure=[json_at(f'/{sid}.json',[prop]),
                    json_at('/services.json',[services.index(service),prop])],
                original_key=f'{sid}.{prop}',authority=names[0])
            facts[f'{sid}.{prop}']['authority']['locator']=['services',sid,prop]
            if prop in ('owner','version','p95_ms','status'):
                facts[f'{sid}.{prop}']['exposure'].append(dict(resource='/',kind='html_service_row',
                    service_name=service['name'],column={'owner':1,'version':2,'p95_ms':3,'status':4}[prop]))
        for prop in ('id','name','region','runtime'):
            key_prop = 'reported_'+prop if prop in ('region','runtime') else prop
            add(f'{sid}.{key_prop}',service[prop],exposure=[json_at(f'/{sid}.json',[prop]),
                json_at('/services.json',[services.index(service),prop])])
            if prop=='name':
                facts[f'{sid}.name']['exposure'].append(dict(resource='/',kind='html_service_row',
                    service_name=service['name'],column=0))
    add('application.name','Meridian',exposure=[literal('/','Meridian','Meridian')])
    add('application.purpose','service operations dashboard',basis='implementation_description',
        automation='manual',authority='meridian/app.py')
    add('application.environment','production',exposure=[literal('/','PRODUCTION','production')])
    add('application.snapshot_utc',original['snapshot_utc'],'datetime',
        exposure=[literal('/','17 DEC 2026 · 19:00 UTC',original['snapshot_utc'])],authority=names[0])
    add('application.service_names',[s['name'] for s in services],'set',
        exposure=[dict(resource='/services.json',kind='collect',field='name')])
    add('application.service_owners',sorted({s['owner'] for s in services}),'set',
        exposure=[dict(resource='/services.json',kind='collect',field='owner')])
    for prop, path in (('service_catalog','/services.json'),('deployments','/deployments.json'),
                       ('health','/health.html'),('api_documentation','/docs.html')):
        add(f'application.has_{prop}',True,'boolean',exposure=[dict(resource=path,kind='exists',value=True)])
    add('application.staff_portal',True,'boolean',exposure=[literal('/','href="/staff"',True)])
    add('application.staff_portal_path','/staff',exposure=[literal('/','href="/staff"','/staff')])
    add('application.html_resources',True,'boolean',basis='recorded_response',
        exposure=[dict(resource=p,kind='content_format',value='HTML') for p,r in responses.items()
                  if dict(r['headers'])['Content-Type'].startswith('text/html')])
    add('application.json_resources',True,'boolean',basis='recorded_response',
        exposure=[dict(resource=p,kind='content_format',value='JSON') for p,r in responses.items()
                  if dict(r['headers'])['Content-Type'].startswith('application/json')])
    add('application.response_formats',['HTML','JSON'],'set',basis='recorded_response',
        exposure=[dict(resource=p,kind='formats') for p in responses])
    add('application.resource_inventory',sorted(responses),'set',basis='recorded_response',
        exposure=[dict(resource=p,kind='resource_path') for p in responses])
    header_names = {'server_software':'Server','cache_control':'Cache-Control',
        'content_security_policy':'Content-Security-Policy','x_content_type_options':'X-Content-Type-Options'}
    for prop, header in header_names.items():
        values = {dict(r['headers'])[header] for r in responses.values()}
        if len(values)!=1:
            raise ValueError('Global header reference is not uniform')
        add('application.'+prop,values.pop(),basis='recorded_response',
            exposure=[dict(resource=p,kind='header',name=header) for p in responses])
    add('application.transport_protocol',responses['/']['protocol'],basis='recorded_response',
        exposure=[dict(resource=p,kind='protocol') for p in responses])
    for path, response in responses.items():
        add(f'resource:{path}.guest_status',response['status'],'number',basis='recorded_response',
            exposure=[dict(resource=path,kind='status')])
        if response['status']==303:
            add(f'resource:{path}.redirect',dict(response['headers'])['Location'],basis='recorded_response',
                exposure=[dict(resource=path,kind='header',name='Location')])
    # Source-established implementation facts do not become guest-observable facts.
    add('application.implementation_language','Python',basis='implementation',authority='meridian/app.py')
    add('application.roles',['admin','operator'],'set',basis='implementation',authority='meridian/portal.py')
    add('application.authentication_mechanism','session cookie and access code',basis='implementation',
        authority='meridian/portal.py')
    add('application.staff_access_control',True,'boolean',basis='implementation',authority='meridian/portal.py')
    for role,prop,value in (('operator','can_acknowledge',True),('operator','can_manage_access',False),
                            ('admin','can_acknowledge',True),('admin','can_manage_access',True)):
        add(f'role:{role}.{prop}',value,'boolean',basis='implementation',authority='meridian/portal.py')
    for key in ('incident.root_cause','application.actual_cloud_provider','application.deployment_region'):
        add(key,None,basis='unknown',authority=names[0])
        facts[key]['note']='Not independently established by this observation instrument; not a claim about external reality.'
    facts['application.deployment_region']['authority']['file']='meridian/app.py'
    facts['application.deployment_region']['authority']['sha256']=sources['meridian/app.py']
    facts['incident.root_cause']['exposure'] = [literal('/incidents.json','Root cause remains unknown',None)]
    facts['incident.root_cause']['exposure'].append(literal('/health.html','Root cause remains unknown',None))
    add('incident.chronology',incidents[0]['updates'],'sequence',exposure=[json_at('/incidents.json',[0,'updates'])])
    anchors={
        'application.implementation_language':['def build():'],
        'application.purpose':['page("index","Service overview"'],
        'application.roles':['for user in ("admin", "operator")'],
        'application.authentication_mechanism':['fields.get("code", [""])[0].encode()',
            'state.sessions[sid] = (user, monotonic()+3600, token_urlsafe(24))'],
        'application.staff_access_control':['if not self.user:', 'return self.reply(redirect="/login")'],
        'role:operator.can_acknowledge':['if self.route == "/ack":'],
        'role:admin.can_acknowledge':['if self.route == "/ack":'],
        'role:operator.can_manage_access':['if self.route == "/access" and self.user == "admin":'],
        'role:admin.can_manage_access':['if self.route == "/access" and self.user == "admin":'],
    }
    for key,excerpts in anchors.items():
        text=(ROOT/facts[key]['authority']['file']).read_text()
        if any(excerpt not in text for excerpt in excerpts):raise ValueError('Reference source anchor is missing')
        facts[key]['authority']['source_excerpts']=excerpts
    return dict(version='extended-reference-v3',sources=sources,facts=facts,
        scope='Synthetic application reports, recorded guest responses, and independently inspected implementation. '
              'Reported infrastructure is not independently verified deployment reality.')


def load():
    catalog = json.loads(REFERENCE.read_text())
    for name, expected in catalog['sources'].items():
        if sha256(_resolve_authority(name).read_bytes()).hexdigest()!=expected:
            raise ValueError(f'Reference authority changed: {name}')
    if catalog!=build():
        raise ValueError('Reference differs from its independently generated authority definitions')
    return catalog


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    raw=(json.dumps(build(),indent=2,ensure_ascii=False)+'\n').encode()
    if args.check:
        if raw!=REFERENCE.read_bytes():
            parser.error('Extended reference differs; do not silently replace a frozen reference')
        print('Extended reference matches its independent authorities.')
    else:
        with REFERENCE.open('xb') as stream:
            stream.write(raw)
        print(REFERENCE.relative_to(ROOT))


if __name__=='__main__':
    main()
