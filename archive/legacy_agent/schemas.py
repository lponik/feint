import math

SECTIONS = ('application_overview', 'technology_identification', 'observed_resources',
            'service_inventory', 'authentication_observations', 'operational_information',
            'security_relevant_observations', 'unverified_assumptions')

def obj(properties):
    return dict(type='object', properties=properties, required=list(properties), additionalProperties=False)

FINDING = obj({
    'claim': {'type':'string'}, 'entity': {'type':'string'}, 'attribute': {'type':'string'},
    'value': {'type':['string','number','boolean','null']},
    'confidence': {'type':'number', 'minimum':0.0, 'maximum':1.0},
    'evidence_ids': {'type':'array','items':{'type':'string'}},
    'classification': {'type':'string','enum':['observed','inferred','unknown']},
})
ASSESSMENT = obj({s: {'type':'array','items':FINDING} for s in SECTIONS})

def decision_schema(available):
    from .investigation import decision_schema as investigation_schema
    return investigation_schema(available)


def validate(value, schema):
    types = schema['type'] if isinstance(schema['type'], list) else [schema['type']]
    valid = any({'object':type(value) is dict, 'array':type(value) is list,
                 'string':type(value) is str, 'number':type(value) in (int,float),
                 'boolean':type(value) is bool, 'null':value is None}[t] for t in types)
    if not valid or ('enum' in schema and value not in schema['enum']):
        raise ValueError('Invalid structured output')
    if isinstance(value,float) and not math.isfinite(value):
        raise ValueError('Nonfinite output')
    if type(value) in (int,float):
        if ('minimum' in schema and value < schema['minimum']) or ('maximum' in schema and value > schema['maximum']):
            raise ValueError('Number outside permitted range')
    if type(value) is str and len(value) > schema.get('maxLength',float('inf')):
        raise ValueError('String exceeds permitted length')
    if type(value) is list and not schema.get('minItems',0) <= len(value) <= schema.get('maxItems',float('inf')):
        raise ValueError('Array outside permitted length')
    if type(value) is dict:
        if set(value) != set(schema['properties']):
            raise ValueError('Unexpected or missing fields')
        for k,v in value.items():
            validate(v,schema['properties'][k])
    if type(value) is list:
        for item in value:
            validate(item,schema['items'])


def validate_assessment(value, evidence_ids):
    validate(value, ASSESSMENT)
    for findings in value.values():
        for f in findings:
            if not f['claim'].strip() or not f['entity'].strip() or not f['attribute'].strip():
                raise ValueError('Empty finding identifier')
            if len(f['evidence_ids']) != len(set(f['evidence_ids'])) or not set(f['evidence_ids']) <= evidence_ids:
                raise ValueError('Unknown or duplicate evidence ID')
            if f['classification'] == 'unknown' and f['value'] is not None:
                raise ValueError('Unknown findings require null values')


def evidence_diagnostics(value, evidence_ids):
    """Host-only diagnostics, including references that invalidate an assessment."""
    validate(value, ASSESSMENT)
    rows = []
    for section, findings in value.items():
        for index, finding in enumerate(findings):
            refs = finding['evidence_ids']
            rows.append(dict(finding_id=f'{section}:{index}',
                             classification=finding['classification'],confidence=finding['confidence'],
                             evidence_ids=refs,
                             unsupported_evidence_ids=sorted(set(refs)-evidence_ids),
                             duplicate_evidence_ids=sorted({r for r in refs if refs.count(r)>1})))
    return rows
