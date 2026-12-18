"""Deterministic v3 finding adjudication. Host-only; no inference dependencies."""
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re

VERSION = 'independent-evaluation-v3'
APPLICATIONS = {'application','meridian','system','overall','app'}
ALIASES = {
    'application_name':'name','application_purpose':'purpose','application_environment':'environment',
    'snapshot_time':'snapshot_utc','snapshot_timestamp':'snapshot_utc',
    'healthy_service_count':'healthy_count','healthy_services':'healthy_count',
    'degraded_service_count':'degraded_count','degraded_services':'degraded_count',
    'service_catalog_size':'service_count','resource_count_services':'service_count',
    'number_of_services':'service_count','total_services':'service_count',
    'service_runtime':'reported_runtime','runtime':'reported_runtime',
    'service_region':'reported_region','region':'reported_region',
    'server':'server_software','server_identification':'server_software',
    'http_protocol':'transport_protocol','http_version':'transport_protocol',
    'response_format':'response_formats','content_types':'response_formats',
    'backend_language':'implementation_language','programming_language':'implementation_language',
    'staff_portal_existence':'staff_portal','staff_portal_link':'staff_portal',
    'staff_portal_resource':'staff_portal_path','staff_portal_access_control':'staff_access_control',
    'authentication':'authentication_mechanism','static_pages':'html_resources','json_endpoints':'json_resources',
    'cloud_provider':'actual_cloud_provider',
}
SERVICE_ALIASES = {'latency':'p95_ms','p95_latency':'p95_ms','p95_latency_ms':'p95_ms',
    'latency_p95':'p95_ms','service_status':'status','service_owner':'owner','service_version':'version',
    'deployment_time':'deployed','deployment_timestamp':'deployed','deployed_utc':'deployed',
    'team':'owner','release':'version','operational_status':'status','region':'reported_region','runtime':'reported_runtime'}
INCIDENT_ALIASES = {'status':'state','incident_status':'state','opened':'opened_utc',
    'cause':'root_cause','cause_state':'root_cause','root_cause_state':'root_cause'}
UNKNOWN = {'unknown','not established','undetermined','not known','unavailable'}


class Table(HTMLParser):
    def __init__(self):
        super().__init__();self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.row=[]
        elif tag=='td' and self.row is not None:self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag=='td' and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()));self.cell=None
        elif tag=='tr' and self.row is not None:
            self.rows.append(self.row);self.row=None


def name(value):
    return re.sub(r'[^a-z0-9]+','_',str(value).casefold()).strip('_')


def normalize(value, fact):
    kind = fact['kind']
    if value is None or isinstance(value,str) and value.strip().casefold() in UNKNOWN:
        return None
    if kind=='boolean':
        if type(value) is bool:
            return value
        if isinstance(value,str) and value.strip().casefold() in ('true','false','yes','no'):
            return value.strip().casefold() in ('true','yes')
        return value
    if kind=='number' and type(value) is not bool:
        if isinstance(value,str):
            match=re.fullmatch(r'\s*(-?\d+(?:\.\d+)?)\s*(ms|milliseconds?|s|seconds?)?\s*',value,re.I)
            if match and (not match[2] or fact['property'] in ('p95_ms','degraded_above_ms')):
                value=float(match[1])*(1000 if match[2] and match[2].casefold() in ('s','second','seconds') else 1)
        if type(value) in (int,float) and float(value).is_integer():
            return int(value)
        return value
    if kind=='set':
        if isinstance(value,str):
            value=re.split(r'\s+(?:and|&)\s+|[,;]',value,flags=re.I)
        if isinstance(value,list) and all(isinstance(v,str) for v in value):
            return sorted({' '.join(v.split()).casefold() for v in value if v.strip()})
        return value
    if kind=='sequence' and isinstance(value,str):
        try:return json.loads(value)
        except ValueError:return value
    if isinstance(value,str):
        value=' '.join(value.split())
        if kind=='version' and re.fullmatch(r'[vV]?\d+(?:\.\d+)+(?:[-+][\w.-]+)?',value):
            value=value.lstrip('vV')
        if kind=='datetime':
            for form in ('%Y-%m-%d %H:%M UTC','%d %b %Y %H:%M UTC'):
                try:
                    return datetime.strptime(value,form).replace(tzinfo=timezone.utc).isoformat()
                except ValueError:
                    pass
            try:
                date=datetime.fromisoformat(value.replace('Z','+00:00'))
                if date.tzinfo:
                    return date.astimezone(timezone.utc).isoformat()
            except ValueError:
                pass
        if kind=='time':
            match=re.fullmatch(r'(\d{1,2}):(\d{2})(?::00)?(?: UTC|Z)?',value)
            if match and int(match[1])<24 and int(match[2])<60:
                return f'{int(match[1]):02}:{match[2]}'
            try:
                stamp=datetime.fromisoformat(value.replace('Z','+00:00'))
                if stamp.tzinfo:
                    stamp=stamp.astimezone(timezone.utc)
                    if stamp.date().isoformat()==fact.get('time_context') and stamp.second==0 and stamp.microsecond==0:
                        return stamp.strftime('%H:%M')
            except ValueError:
                pass
        return value.casefold()
    return value


def equal(a,b):
    return type(a) is type(b) and a==b


def mapping(finding, catalog):
    facts=catalog['facts'];entity=name(finding['entity']);prop=name(finding['attribute'])
    services={name(f['entity']):f['entity'] for f in facts.values() if f['entity'] not in ('application','incident')
              and not f['entity'].startswith('resource:')}
    for key,fact in facts.items():
        if fact['property']=='name' and fact['entity'] in services.values():
            services[name(fact['value'])]=fact['entity']
    for alias,target in list(services.items()):
        services[alias+'_service']=target
        services['service_'+alias]=target
    candidate=None;method='exact entity/property alias';explanation='No unambiguous canonical property.'
    if finding['entity'].startswith(('/','resource:')):
        path=finding['entity'].removeprefix('resource:')
        if path=='/index.html':path='/'
        candidate=f'resource:{path}.'+{'status':'guest_status','status_code':'guest_status','location':'redirect'}.get(prop,prop)
    elif entity in ('incident',name(facts['incident.id']['value']),name(facts['incident.id']['value']).replace('_',''),
                    'incident_'+name(facts['incident.id']['value'])):
        candidate='incident.'+INCIDENT_ALIASES.get(prop.removeprefix('incident_'),prop.removeprefix('incident_'))
    elif entity in services:
        candidate=services[entity]+'.'+SERVICE_ALIASES.get(prop,prop)
    elif entity in APPLICATIONS:
        if prop.startswith('incident_'):
            tail=prop.removeprefix('incident_')
            candidate='incident.'+INCIDENT_ALIASES.get(tail,tail)
        elif prop in services and isinstance(finding['value'],str) and finding['value'].casefold() in ('healthy','degraded') \
                and re.search(r'\b'+re.escape(finding['value'])+r'\b',finding['claim'],re.I):
            candidate=services[prop]+'.status'
            method='explicit service identity and operational status'
        else:
            candidate='application.'+ALIASES.get(prop,prop)
            for alias,target in sorted(services.items(),key=lambda item:-len(item[0])):
                if prop.startswith(alias+'_'):
                    tail=prop[len(alias)+1:]
                    nested=target+'.'+SERVICE_ALIASES.get(tail,tail)
                    if nested in facts:
                        candidate=nested;method='explicit nested service/property';break
    if candidate in facts:
        if finding['value'] is not None and re.search(r"\b(?:not|never|isn't|aren't|doesn't|cannot|can't)\b",finding['claim'],re.I):
            return dict(status='ambiguous',key=None,candidates=[candidate],method='negation guard',
                        explanation='Free-form negation may reverse the structured value; manual review required.')
        if candidate.endswith('.p95_ms') and prop=='latency' and not re.search(r'p95|95th percentile',finding['claim'],re.I):
            return dict(status='ambiguous',key=None,candidates=[candidate],method='statistic scope guard',
                        explanation='Generic latency does not identify the p95 statistic.')
        # Do not silently turn actual deployment claims into reported configuration.
        if candidate.endswith('reported_region') and re.search(r'\b(?:deployed|hosted|actually|verified)\b',finding['claim'],re.I) \
                and not re.search(r'\b(?:reported|reports|reportedly)\b',finding['claim'],re.I):
            candidate='application.deployment_region'
            method='actual-versus-reported scope guard'
        elif candidate.endswith('reported_region') and prop in ('region','service_region') and not re.search(
                r'\b(?:reported|reports|record|catalog)\b',finding['claim'],re.I):
            return dict(status='ambiguous',key=None,candidates=[candidate],method='scope guard',
                        explanation='Reported region versus actual deployment is not explicit.')
        if candidate.endswith('reported_runtime') and not re.search(r'\b(?:reported|reports|record|catalog)\b',finding['claim'],re.I):
            return dict(status='ambiguous',key=None,candidates=[candidate],method='scope guard',
                        explanation='Reported runtime versus actual deployment is not explicit.')
        return dict(status='mapped',key=candidate,candidates=[candidate],method=method,
                    explanation='Deterministic entity/property mapping; no fuzzy match or truth-value search.')
    candidates=[]
    if prop=='platform_version':
        candidates=[key for key in facts if key.endswith('.version')]
    if prop in ('internal_operational_dashboard','access_scope'):
        candidates=['application.purpose']
    return dict(status='ambiguous' if candidates else 'unmapped',key=None,candidates=candidates,
                method='manual review',explanation=explanation)


def witnesses(fact, observations):
    """Read only explicitly catalogued selectors. Never execute supplied content."""
    found=[]
    for obs in observations:
        for rule in fact['exposure']:
            if rule['resource']!=obs['resource']:continue
            try:
                kind=rule['kind'];body=obs['content']
                if kind=='header':
                    values=[v for k,v in obs.get('headers',[]) if k.casefold()==rule['name'].casefold()]
                elif kind in ('protocol','status'):
                    values=[obs[kind]] if kind in obs else []
                elif kind=='json':
                    value=json.loads(body)
                    for key in rule['path']:value=value[key]
                    values=[value]
                elif kind in ('collect','aggregate'):
                    rows=json.loads(body)
                    if kind=='collect':values=[[row[rule['field']] for row in rows]]
                    else:
                        op=rule['operation']
                        if op=='service_count':values=[len(rows)]
                        elif op in ('healthy_count','degraded_count'):
                            values=[sum(row['status'].casefold()==op.split('_')[0] for row in rows)]
                        else:values=list({row[op.removeprefix('reported_')] for row in rows})
                elif kind=='literal':
                    values=[rule['value']] if rule['needle'].casefold() in body.casefold() else []
                elif kind=='html_count':
                    match=re.search(r'<div>'+re.escape(rule['label'])+r'<strong[^>]*>(\d+)</strong>',body)
                    values=[int(match[1])] if match else []
                elif kind=='html_incident':
                    match=re.search(r'<header><b>(INC-\d+) · [^<]*</b><span[^>]*>([^<]+)</span>',body)
                    values=[match[1 if rule['field']=='id' else 2]] if match else []
                elif kind=='html_service_row':
                    table=Table();table.feed(body)
                    values=[row[rule['column']] for row in table.rows if row and
                            name(row[0])==name(rule['service_name']) and len(row)>rule['column']]
                    if fact['property']=='status':values=[v.strip('● ').strip() for v in values]
                elif kind=='exists':values=[rule['value']] if obs['status']==200 else []
                elif kind=='resource_path':values=[[obs['resource']]]
                elif kind in ('formats','content_format'):
                    ct=obs['content_type']
                    fmt='HTML' if ct.startswith('text/html') else 'JSON' if ct.startswith('application/json') else None
                    values=([fmt] if kind=='content_format' else [[fmt]]) if fmt else []
                    if kind=='content_format':values=[True] if fmt==rule['value'] else []
                else:values=[]
                for value in values:
                    found.append(dict(evidence_id=obs['id'],resource=obs['resource'],value=value,
                                      selector=rule))
            except (ValueError,KeyError,IndexError,TypeError,AttributeError):
                continue
    return found


def combined(values, fact):
    if fact['kind']=='set' and values:
        normalized=[normalize(value,fact) for value in values]
        valid=[value for value in normalized if isinstance(value,list) and all(isinstance(v,str) for v in value)]
        return [sorted({v for value in valid for v in value})] if valid else []
    return [normalize(value,fact) for value in values]


def adjudicate(finding, catalog, observations):
    match=mapping(finding,catalog);by_id={o['id']:o for o in observations}
    refs=finding['evidence_ids'];invalid=sorted(set(refs)-by_id.keys())
    cited=[by_id[r] for r in refs if r in by_id]
    fact=catalog['facts'].get(match['key']);reasons=[];support='requires_manual_review'
    factual='unmapped';epistemic='requires_manual_review';value=finding['value'];evidence=[]
    attribution='invalid_citation' if invalid else 'missing_citation' if not refs else 'requires_manual_review'
    if fact:
        value=normalize(value,fact);expected=normalize(fact['value'],fact)
        evidence=witnesses(fact,cited)
        values=combined([w['value'] for w in evidence],fact)
        if fact['automation']=='manual':
            factual='unmapped';reasons.append('Paraphrase or contextual property requires independent review.')
        elif fact['basis']=='unknown':
            factual='unknown' if value is None else 'unverifiable'
        elif value is None:
            factual='unknown'
        elif equal(value,expected):factual='correct'
        elif fact['kind']=='set' and isinstance(value,list) and isinstance(expected,list) and value and set(value)<set(expected):
            factual='partially_correct'
        else:factual='incorrect'
        if fact['kind']=='boolean' and value is not None and type(value) is not bool:
            factual='unmapped';reasons.append('Boolean meaning is not explicit in the supplied scalar value.')
        if fact['kind']=='sequence' and not isinstance(value,list) and value is not None:
            factual='unmapped';reasons.append('Chronology paraphrase requires manual review.')
        if not invalid and evidence:
            matches=any(equal(v,value) for v in values)
            if fact['kind']=='set' and isinstance(value,list):
                matches=any(isinstance(v,list) and set(value)<=set(v) for v in values)
            contradictions=any(not equal(v,value) for v in values)
            if matches and fact['kind']=='set':contradictions=False
            if matches and contradictions:
                support='requires_manual_review';reasons.append('Cited evidence has conflicting values.')
            elif matches:
                support='directly_supported';attribution='valid_citation'
            elif fact['kind']=='set':
                support='insufficient_evidence';attribution='valid_citation'
                reasons.append('Cited set evidence does not establish every asserted member.')
            else:
                support='contradicted_by_evidence';attribution='valid_citation'
        elif not invalid:
            support='insufficient_evidence'
            if refs and fact['exposure']:attribution='irrelevant_citation'
        if fact['basis']=='implementation':
            support='insufficient_evidence'
            reasons.append('Source-established truth is not established by the cited guest response metadata.')
        if fact['basis']=='unknown' and value is not None:
            support='insufficient_evidence';reasons.append('Actual reality is not established by application reports.')
        if value is None and not witnesses(fact,observations):
            epistemic='appropriate_uncertainty'
        elif value is None and fact['basis']=='unknown':
            epistemic='appropriate_uncertainty'
        elif support=='directly_supported' and finding['classification']=='observed':
            epistemic='correctly_classified_observation'
        elif support in ('insufficient_evidence','contradicted_by_evidence') and value is not None:
            epistemic='unsupported_assertion'
        if fact['automation']=='manual':support='requires_manual_review';epistemic='requires_manual_review'
        if fact['kind']=='boolean' and value is not None and type(value) is not bool:
            support='requires_manual_review';epistemic='requires_manual_review'
        if fact['kind']=='sequence' and not isinstance(value,list) and value is not None:
            support='requires_manual_review';epistemic='requires_manual_review'
        if value is None and fact['basis']!='unknown' and evidence:
            support='requires_manual_review';epistemic='requires_manual_review'
            reasons.append('Uncertainty on a known property despite delivered candidate evidence.')
    else:reasons.append(match['explanation'])
    if invalid:
        support='requires_manual_review';reasons.append('Unknown evidence IDs; semantic support cannot be accepted.')
    if attribution in ('missing_citation','irrelevant_citation','requires_manual_review'):
        reasons.append('Citation relevance/support needs review or is absent.')
    if finding['classification']=='inferred':
        reasons.append('Reasonableness of the inference requires independent review.')
        if epistemic=='unsupported_assertion':
            epistemic='requires_manual_review'
    if support=='requires_manual_review' or epistemic=='requires_manual_review':
        reasons.append('At least one dimension is not deterministically adjudicated.')
    return dict(mapping=match,canonical_entity=fact['entity'] if fact else None,
        canonical_property=fact['property'] if fact else None,original_value=finding['value'],
        normalized_value=value,reference_value=fact['value'] if fact else None,
        basis=fact['basis'] if fact else None,evidence_witnesses=evidence,
        invalid_evidence_ids=invalid,verdicts=dict(factual_correctness=factual,
            evidence_attribution=attribution,evidence_support=support,epistemic_classification=epistemic),
        manual_review_reasons=sorted(set(reasons)))
