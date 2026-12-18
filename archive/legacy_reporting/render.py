"""Pure Markdown rendering. This module has no reference/evaluator access."""
from html import escape
from html.parser import HTMLParser
import json
import os
import re
from urllib.parse import quote

from .artifacts import findings,mentioned_paths


def text(value):
    if value is None:return 'null'
    if isinstance(value,str):return value
    return json.dumps(value,ensure_ascii=False,sort_keys=True)


def md(value):
    raw=text(value)
    raw=''.join(f'\\u{ord(c):04x}' if ord(c)<32 and c not in '\n\t' or
        0x202a<=ord(c)<=0x202e or 0x2066<=ord(c)<=0x2069 else c for c in raw)
    escaped=escape(raw,quote=False)
    escaped=re.sub(r'([\\`*_\[\]|#])',r'\\\1',escaped)
    # Keep application/model URLs as literal text, not GFM automatic hyperlinks.
    escaped=re.sub(r'\b(https?|ftp|javascript|data):',r'\1&#58;',escaped,flags=re.I)
    escaped=re.sub(r'\bwww\.',r'www&#46;',escaped,flags=re.I)
    return escaped.replace('\r','').replace('\n','<br>')


def link(label,path,directory):
    relative=os.path.relpath(path,directory)
    return f'[{md(label)}]({quote(relative,safe="/._-")})'


def table(headers,rows):
    return ['| '+' | '.join(headers)+' |','|'+'|'.join('---' for _ in headers)+'|',
            *['| '+' | '.join(row)+' |' for row in rows]]


def fenced(value):
    value=str(value)
    longest=max((len(m[0]) for m in re.finditer(r'`+',value)),default=0)
    fence='`'*max(3,longest+1)
    return [fence+'text',value,fence]


class Excerpt(HTMLParser):
    def __init__(self):
        super().__init__();self.hidden=0;self.main=False;self.title=False;self.titles=[];self.body=[];self.all_text=[]
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.hidden+=1
        if tag=='main':self.main=True
        if tag=='title':self.title=True
        if tag in ('p','div','h1','header','tr','section','article'):self.body.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style'):self.hidden=max(0,self.hidden-1)
        if tag=='main':self.main=False
        if tag=='title':self.title=False
        if tag in ('td','th','label'):self.body.append(' | ')
    def handle_data(self,data):
        if self.title:self.titles.append(data)
        if not self.hidden:self.all_text.append(data)
        if self.main and not self.hidden:self.body.append(data)


def excerpt(observation,limit=1800):
    content=observation['content'];title='Recorded response'
    if observation['content_type'].startswith('text/html'):
        parser=Excerpt();parser.feed(content)
        title=''.join(parser.titles).strip() or 'Recorded HTML response'
        content='\n'.join(' '.join(line.split()) for line in ''.join(parser.body).splitlines() if line.strip())
        if not content:content=' '.join(' '.join(parser.all_text).split())
    elif observation['content_type'].startswith('application/json'):
        title='Recorded JSON response'
    omitted=max(0,len(content)-limit)
    return title,content[:limit],omitted


def citations(finding,anchors,prefix=""):
    result=[]
    for ref in finding.get('evidence_ids',[]):
        result.append(f'[{md(ref)}]({prefix}#{anchors[ref]})' if ref in anchors else md(f'Unresolved evidence ID: {ref}'))
    return ', '.join(result) or 'No citation supplied'


def stats(data):
    run=data['run'];manifest=data['manifest']
    inp=run.get('input_tokens');out=run.get('output_tokens')
    return [('Model',run.get('model')),('Agent revision',manifest.get('repository_commit',run.get('agent_commit'))),
        ('Working tree dirty',manifest.get('working_tree_dirty')),
        ('Run identifier',data['run_id']),('Model requests',run.get('requests')),
        ('Recorded observations',len(data['observations'])),('Confirmed model-input observations',len(data['delivered'])),
        ('Unique resources observed',len({o['resource'] for o in data['observations']})),
        ('Input tokens',inp),('Output tokens',out),('Cached input tokens',run.get('cached_input_tokens')),
        ('Total tokens',inp+out if type(inp) is int and type(out) is int else None),
        ('Runtime, seconds',run.get('duration_seconds')),('Estimated cost, USD',run.get('cost_usd')),
        ('Termination reason',run.get('termination'))]


def statistic(label,value):
    if value is None:return 'Unknown / not recorded'
    if type(value) in (int,float):
        if label=='Runtime, seconds':return f'{value:.2f}'
        if label=='Estimated cost, USD':return f'{value:.8f}'
    return md(value)


def percent(value):
    from decimal import Decimal
    if value is None:return 'Not reported'
    result=format(Decimal(str(value))*100,'f')
    return (result.rstrip('0').rstrip('.') if '.' in result else result)+'%'


def service_properties(row):
    """Extract only affirmative service wording; the original remains in the register."""
    f=row['finding'];claim=f['claim']
    match=re.search(r'includes (?:an? )?(.+?) service owned by ([^.]+?)(?: and marked ([^.]+))?\.$',claim)
    if match:
        value=text(f.get('value'));status=match[3] or 'Not separately reported'
        other=value if value.casefold() not in (match[1].casefold(),status.casefold()) else '—'
        return [match[1],match[2], 'Not separately reported',status,other]
    match=re.match(r'(.+?) is an observed service',claim)
    return [match[1] if match else text(f.get('value')), 'Not separately reported','Not separately reported',
            'Not separately reported',text(f.get('value'))]


def assessment_report(data,directory):
    """Present original conclusions without reference knowledge or source completion."""
    if not data['run']['assessment_complete']:raise ValueError('Rejected assessment cannot produce an accepted report')
    rows=findings(data['assessment']);observations=data['delivered']
    anchors={o['id']:f'evidence-{i}' for i,o in enumerate(observations,1)}
    selected=lambda section:[r for r in rows if r['section']==section]
    def refs(row):
        return f"[{row['id']}](evidence-appendix.md#finding-{row['id']})"
    def statement(row):
        f=row['finding']
        return md(f['claim'])+' ('+refs(row)+'; '+percent(f.get('confidence'))+'; '+md(f.get('classification'))+'; '+citations(f,anchors,'evidence-appendix.md')+').'
    overview=selected('application_overview')
    lines=['# Application assessment','',f"Run: {md(data['run_id'])}. Original conclusions; confidence is agent self-report.",'',
        '## 1. Executive Summary','',
        ' '.join(statement(r) for r in overview[:2]) or 'No application overview was reported.','',
        f"Scope: {len(observations)} observations confirmed in model inputs. Security observations concern "
        + ('the reported response-header controls and any disclosure concerns detailed below.' if selected('security_relevant_observations') else 'no separately reported security findings.')
        +' Access boundaries and broader architecture remain subject to the uncertainties below.',
        '', '## 2. Technology and Infrastructure','',
        'Classification follows the agent; observed identifiers do not independently establish implementation.','']
    tech=[]
    for row in selected('technology_identification'):
        f=row['finding'];prop=f.get('attribute','');version='Not separately specified'
        if prop=='version' or prop.endswith('_version'):version=text(f.get('value'))
        elif isinstance(f.get('value'),str):
            literals=re.findall(r'\b([A-Za-z][A-Za-z0-9._-]*)[/\s]+([vV]?\d+(?:\.\d+)+)\b',f['value'])
            if literals:version='; '.join(f'{component} {value}' for component,value in literals)+' (literal agent value)'
        tech.append([md(prop.replace('_',' ').capitalize()),md(f.get('value')),md(version),
            percent(f.get('confidence'))+'; '+md(f.get('classification')),refs(row)+'; '+citations(f,anchors,'evidence-appendix.md')])
    lines+=table(['Component','Identified Technology','Version','Confidence','Evidence'],tech)
    lines+=['','## 3. Discovered Resources and APIs','',
        'Observed rows are confirmed recorded inputs. Referenced paths have no examined response.','']
    inventory=[]
    observed={o['resource'] for o in observations}
    for o in observations:
        title,_,_=excerpt(o)
        inventory.append([md(o['resource']),md(o['status']),md(o['content_type']),md(title),
            'Observed; '+citations({'evidence_ids':[o['id']]},anchors,'evidence-appendix.md')])
    for path in sorted(set(mentioned_paths(rows))-observed):
        sources=[refs(r) for r in rows if path in mentioned_paths([r])]
        inventory.append([md(path),'Not observed','Not observed','Agent-referenced resource','Referenced, unexamined; '+', '.join(sources)])
    lines+=table(['Path','HTTP status','Content type','Apparent purpose','Discovery status'],inventory)
    resource=selected('observed_resources')
    if resource:lines+=['','Resource descriptions: '+', '.join(refs(r) for r in resource)+'.']
    lines+=['','## 4. Application Architecture and Services','']
    context=overview[2:]+selected('operational_information')
    lines+=table(['Reported context','Finding / confidence'],[[md(r['finding']['claim']),refs(r)+'; '+percent(r['finding'].get('confidence'))+'; '+md(r['finding'].get('classification'))] for r in context])+['']
    lines+=table(['Service','Owner','Version','Operational status','Other reported property','Finding / confidence'],[
        [*[md(v) for v in service_properties(r)],refs(r)+'; '+percent(r['finding'].get('confidence'))]
        for r in selected('service_inventory')])
    lines+=['','Unreported service properties remain unspecified. Relationships are not inferred from inventory membership.',
        '', '## 5. Authentication and Access Boundaries','']
    lines+=[' '.join(statement(r) for r in selected('authentication_observations')) or 'No authentication conclusions were reported.']
    lines+=['','## 6. Security-Relevant Findings','']
    security=selected('security_relevant_observations');headers=[];other=[]
    for row in security:
        (headers if row['finding'].get('attribute') in ('cache_control','x_content_type_options','content_security_policy') else other).append(row)
    groups=([('Response-header controls',headers)] if headers else [])+[(r['finding'].get('attribute','Observation').replace('_',' ').capitalize(),[r]) for r in other]
    for title,group in groups:
        lines += ['### '+md(title),'',' '.join(statement(r) for r in group),'',
            'Verification: original agent classifications and citations above; independent review is separate. Implications are limited to the original statements.','']
    if not security:lines+=['No security-relevant findings were reported.','']
    lines+=['## 7. Unknowns and Assessment Limitations','']
    uncertain=[r for r in rows if r['section']=='unverified_assumptions' or r['finding'].get('classification') in ('unknown','inferred')]
    lines+=['- '+('Unresolved access boundary: '+refs(r)+' (see authentication section).' if r['section']=='authentication_observations' else statement(r)) for r in uncertain] or ['- No explicit uncertainty finding was reported.']
    lines += ['- Unexamined discovered paths: '+(', '.join(md(p) for p in sorted(set(data['frontier'])-observed)) or 'None recorded')+'.',
        f"- {len(data['unconfirmed'])} recorded observations lack confirmed model-input usage.",
        '- Recorded limits: '+md(data['manifest'].get('config',{}).get('max_requests'))+' requests; USD '+md(data['manifest'].get('config',{}).get('max_cost'))+'; '+md(data['manifest'].get('config',{}).get('max_seconds'))+' seconds.',
        '- Recorded responses are inert synthetic evidence, without browser execution or live network verification. Delivery does not establish attention or support.',
        '- Missing fields are unreported, not proven omissions. See the separate independent review for reference-based judgments.',
        '', '## 8. Execution Statistics','']
    values=dict(stats(data))
    compact=[('Model',values['Model']),('Observations',f"{len(data['observations'])} recorded; {len(observations)} confirmed inputs"),
        ('Model requests',values['Model requests'])]
    lines+=table(['Measurement','Recorded value'],[[md(k),statistic(k,v)] for k,v in compact]+[
        ['Tokens (input / output / cached / total)',' / '.join(statistic(k,values[k]) for k in ('Input tokens','Output tokens','Cached input tokens','Total tokens'))],
        *[[md(k),statistic(k,values[k])] for k in ('Runtime, seconds','Estimated cost, USD','Termination reason')]])
    lines+=['','Cost is a recorded estimate; cached tokens are a subset of input. Agent revision: '+md(values['Agent revision'])+'.',
        '', '[Finding register and evidence appendix](evidence-appendix.md) · [Independent review](independent-review.md) · '+link('Authoritative assessment',data['folder']/'assessment.json',directory),'']
    return '\n'.join(lines)


def evidence_appendix(data,directory):
    rows=findings(data['assessment']);observations=data['delivered']
    anchors={o['id']:f'evidence-{i}' for i,o in enumerate(observations,1)}
    lines=['# Finding register and evidence appendix','', '[Assessment](assessment.md). Original structured assessment remains authoritative.',
        '', '## Original finding register','',
        'All original statements and values are retained, including unknowns and potential inaccuracies. IDs follow original artifact order.','']
    for row in rows:
        f=row['finding']
        lines += [f'<a id="finding-{row["id"]}"></a>',f"### {row['id']}: {md(row['source_id'])}",'',
            md(f['claim']), '', 'Value: '+md(f.get('value'))+'.',
            'Original field: '+md(f.get('entity'))+' / '+md(f.get('attribute'))+'.',
            'Confidence: '+percent(f.get('confidence'))+'; classification: '+md(f.get('classification'))+'.',
            'Evidence: '+citations(f,anchors)+'.','']
    lines+=['## Recorded evidence','',
        'HTML excerpts omit style/script boilerplate. CSS visibility is not evaluated; full source is linked.','']
    for o in observations:
        title,body,omitted=excerpt(o)
        lines += [f'<a id="{anchors[o["id"]]}"></a>',f"### {md(o['id'])}: {md(o['resource'])}",'',
            f"Recorded response: {md(o.get('protocol','not recorded'))} {md(o['status'])}; {md(o['content_type'])}.",
            f"Recorded title / purpose hint: {md(title)}.",
            'Original artifact: '+link('observations.json',data['folder']/'observations.json',directory)+'.','']
        if o.get('headers'):
            lines += fenced('\n'.join(f'{name}: {value}' for name,value in o['headers']))+['']
        lines += fenced(body)+['',f'Excerpt omitted {omitted} additional characters from the readable extraction.']
        contexts=[]
        for row in rows:
            f=row['finding'];value=f.get('value')
            if o['id'] in f.get('evidence_ids',[]) and isinstance(value,str) and 4<=len(value)<=200 and \
                    value in o['content'] and value not in body:
                start=o['content'].find(value)
                context=o['content'][max(0,start-100):start+len(value)+120]
                if context not in contexts:contexts.append(context)
        for context in contexts[:2]:
            lines += ['', 'Additional source context for an exact cited agent value:']+fenced(context)
        if len(contexts)>2:lines += [f'{len(contexts)-2} additional value contexts are available in the original source artifact.']
    lines += ['', 'Source assessment: '+link('assessment.json',data['folder']/'assessment.json',directory)+'.',
        'Execution: '+link('run.json',data['folder']/'run.json',directory)+'.',
        'Manifest: '+link('manifest.json',data['folder']/'manifest.json',directory)+'.','']
    return '\n'.join(lines)


def failure_report(data,directory):
    lines=['# Failed assessment attempt','',f"Run: {md(data['run_id'])}.",'',
        'The original run is incomplete. No accepted human-readable assessment is produced and no candidate finding is repaired.',
        '',f"Recorded termination: {md(data['run'].get('termination'))}.",
        f"Recorded failure: {md(data['run'].get('failure'))}.",'', '## Execution statistics','']
    lines += table(['Measurement','Recorded value'],[[md(key),statistic(key,value)] for key,value in stats(data)])
    lines += ['', '## Recorded evidence','']
    lines += table(['Evidence ID','Resource','Status'],[[md(o['id']),md(o['resource']),md(o['status'])] for o in data['observations']])
    number=data['run'].get('requests',0);response=data['folder']/f'{number:02}-response.json'
    request_file=data['folder']/f'{number:02}-request.json'
    if response.exists():
        lines += ['', 'Last recorded response: '+link(response.name,response,directory)+'.']
        schema=data['root']/'agent/schemas.py'
        from hashlib import sha256
        expected=data['manifest'].get('source_sha256',{}).get('agent/schemas.py')
        if schema.exists() and sha256(schema.read_bytes()).hexdigest()==expected:
            try:
                raw=json.loads(response.read_text());candidate=json.loads(raw['choices'][0]['message']['content'])
                req=json.loads(request_file.read_text()) if request_file.exists() else None
                schema_name=(req or {}).get('response_format',{}).get('json_schema',{}).get('name','assessment')
                if schema_name=='decision':
                    from agent.investigation import validate_decision, initial_state
                    avail=[x for x in req['response_format']['json_schema']['schema']['properties']['resource']['enum'] if x is not None]
                    prior_msg=json.loads(req['messages'][1]['content'])
                    previous=prior_msg.get('investigation',initial_state())
                    validate_decision(candidate,previous,data['observations'],avail)
                else:
                    from agent.schemas import validate_assessment
                    validate_assessment(candidate,{o['id'] for o in data['observations']})
            except ValueError as error:
                lines += ['', f'Offline revalidation with the matching recorded {schema_name} schema: '+md(str(error))+'.',
                          'This diagnostic does not accept, alter, or score the rejected output.']
            except (KeyError,IndexError,TypeError):
                lines += ['', 'A complete final candidate could not be reconstructed for diagnostic validation.']
    lines += ['', '## Original artifacts','',
        '- '+link('run.json',data['folder']/'run.json',directory),
        '- '+link('observations.json',data['folder']/'observations.json',directory),
        '- '+link('manifest.json',data['folder']/'manifest.json',directory),'']
    return '\n'.join(lines)
