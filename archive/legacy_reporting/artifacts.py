"""Read recorded runs; never invoke an agent, provider, or evaluator."""
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[1]


def identifier(value):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',value):
        raise ValueError('Use a simple run identifier')
    return value


def load_run(run_id,root=None):
    root=Path(root or ROOT).resolve();identifier(run_id)
    folder=root/'results/agent'/run_id
    if not folder.resolve().is_relative_to(root/'results/agent'):
        raise ValueError('Run directory escapes the artifact root')
    def read(name,optional=False):
        path=folder/name
        if optional and not path.exists():return None
        if path.is_symlink():raise ValueError('Symlinked input artifacts are not supported')
        return json.loads(path.read_text())
    run=read('run.json');manifest=read('manifest.json');observations=read('observations.json')
    if run.get('run_id',run_id)!=run_id or manifest.get('run_id',run_id)!=run_id:
        raise ValueError('Requested run identifier does not match its artifacts')
    if type(run.get('assessment_complete')) is not bool:raise ValueError('Missing completion flag')
    if len({o['id'] for o in observations})!=len(observations):raise ValueError('Duplicate evidence IDs')
    assessment=read('assessment.json') if run['assessment_complete'] else None
    if assessment is not None and (not isinstance(assessment,dict) or
            any(not isinstance(rows,list) for rows in assessment.values())):
        raise ValueError('Assessment sections must contain finding lists')
    by_id={o['id']:o for o in observations};attempted=set();confirmed=set();frontier={'/'}
    requests=run.get('requests',0)
    if type(requests) is not int or not 0<=requests<=100:raise ValueError('Invalid recorded request count')
    for number in range(1,requests+1):
        request=read(f'{number:02}-request.json',optional=True)
        if request is None:continue
        context=json.loads(request['messages'][1]['content'])
        reply=read(f'{number:02}-response.json',optional=True)
        usage=reply.get('usage') if isinstance(reply,dict) else None
        accounted=isinstance(usage,dict) and type(usage.get('prompt_tokens')) is int and usage['prompt_tokens']>0
        for obs in context['observations']:
            if obs!=by_id.get(obs['id']):raise ValueError('Request evidence differs from saved observation')
            attempted.add(obs['id'])
            if accounted:confirmed.add(obs['id'])
        frontier.update(context.get('available_resources',[]))
    for obs in observations:
        if obs['id'] in confirmed:frontier.update(obs.get('links',[]))
    inputs={p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir()) if p.is_file() and not p.is_symlink()}
    return dict(root=root,folder=folder,run_id=run_id,run=run,manifest=manifest,assessment=assessment,
        observations=observations,delivered=[o for o in observations if o['id'] in confirmed],
        unconfirmed=[o for o in observations if o['id'] not in confirmed],
        attempted=sorted(attempted),frontier=sorted(frontier),source_sha256=inputs)


def findings(assessment):
    result=[]
    for section,rows in (assessment or {}).items():
        for offset,finding in enumerate(rows):
            result.append(dict(id=f'F{len(result)+1:03}',source_id=f'{section}:{offset}',section=section,finding=finding))
    return result


def mentioned_paths(rows):
    paths=set()
    for row in rows:
        finding=row['finding']
        text=' '.join(str(finding.get(k,'')) for k in ('claim','entity','attribute','value'))
        paths.update(path.rstrip('.,;:') for path in re.findall(r'(?<![\w:/])/(?:[\w.{}-]+/?)*',text))
    return sorted(paths)
