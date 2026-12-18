"""Offline independent evaluation: python3 -B -m evaluation.evaluate_run RUN_ID."""
import argparse
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

from agent.environment import Environment
from agent.schemas import validate
from agent.schemas import ASSESSMENT
from evaluation.catalog import load, REFERENCE
from evaluation.measurements import summarize_findings, ratio
from evaluation.policy import VERSION, adjudicate
from evaluation.reassess import prepare, legacy_observation

ROOT=Path(__file__).resolve().parents[1]
POLICY_FILES=('evaluation/catalog.py','evaluation/reference-v3.json','evaluation/policy.py',
    'evaluation/measurements.py','evaluation/evaluate_run.py','evaluation/review.py','evaluation/aggregate.py',
    'evaluation/reassess.py','evaluation/normalization.py','agent/evaluate.py','agent/summarize.py',
    'agent/environment.py','agent/schemas.py')


def encoded(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,sort_keys=True).encode()


def digest(data):
    return sha256(data).hexdigest()


def identity():
    files={name:digest((ROOT/name).read_bytes()) for name in POLICY_FILES}
    return digest(encoded(files)),files


def read_run(run_id):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',run_id):
        raise ValueError('Use a simple run ID')
    folder=ROOT/'results/agent'/run_id
    # Existing replay validates fixture, answer key, assessment, graph and signature.
    prepare(folder,'validation',{})
    artifacts={p.name:p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}
    parsed={name:json.loads(data) for name,data in artifacts.items() if name.endswith('.json')}
    observations=parsed['observations.json'];by_id={o['id']:o for o in observations}
    events=[json.loads(line) for line in artifacts['events.jsonl'].decode().splitlines()]
    request_events={e['request']:e for e in events if e['kind']=='request'}
    if len(request_events)!=sum(e['kind']=='request' for e in events):
        raise ValueError('Duplicate request event IDs')
    usage={e['request'] for e in events if e['kind']=='response' and e['input_tokens']>0}
    for event in events:
        if event['kind']=='response':
            number=event['request']
            if number not in request_events:raise ValueError('Usage has no corresponding request')
            recorded=parsed[f'{number:02}-response.json']['usage']
            if recorded['prompt_tokens']!=event['input_tokens'] or recorded['completion_tokens']!=event['output_tokens']:
                raise ValueError('Response usage differs from accounting event')
    confirmed=set();attempted=set()
    for number,event in request_events.items():
        body=parsed[f'{number:02}-request.json']
        if digest(encoded(body))!=event['request_sha256']:
            raise ValueError('Recorded request hash mismatch')
        context=json.loads(body['messages'][1]['content'])
        for observation in context['observations']:
            if observation!=by_id.get(observation['id']):
                raise ValueError('Request evidence differs from saved observation')
            attempted.add(observation['id'])
            if number in usage:confirmed.add(observation['id'])
    env=Environment()
    for obs in observations:env.observe(obs['resource'])
    graph=env.audit_graph()
    full=Environment()
    while full.available:full.observe(full.available[0])
    available=full.observations
    if parsed['manifest.json'].get('observation_representation','flattened-text-v1')=='flattened-text-v1':
        available=[legacy_observation(full,o) for o in available]
    assessment=parsed.get('assessment.json') if parsed['run.json']['assessment_complete'] else None
    if assessment is not None:validate(assessment,ASSESSMENT)
    return dict(run_id=run_id,run=parsed['run.json'],manifest=parsed['manifest.json'],
        original=parsed['evaluation.json'],assessment=assessment,observations=observations,
        delivered=[o for o in observations if o['id'] in confirmed],available=available,graph=graph,
        delivery=dict(confirmed_evidence_ids=sorted(confirmed),attempted_evidence_ids=sorted(attempted),
            uncertain_evidence_ids=sorted(attempted-confirmed),
            definition='Confirmed means included in a hashed request with positive accounted input usage. Not proof of attention.'),
        source_sha256={name:digest(raw) for name,raw in artifacts.items()})


def evaluate(data,catalog):
    rows=[]
    for section,findings in (data['assessment'] or {}).items():
        for index,finding in enumerate(findings):
            rows.append(dict(finding_id=f'{section}:{index}',section=section,finding=deepcopy(finding),
                **adjudicate(finding,catalog,data['delivered'])))
    return rows


def report_for(rows,data,catalog,policy_hash,policy_files):
    measured=summarize_findings(rows,catalog,data['available'],data['delivered'],data['graph'],data['run'])
    original=data['original'];factual=measured['factual_counts']
    mentioned=original.get('resources_mentioned_in_findings',[])
    eligible_resources=set(data['graph']['eligible_successful_resources'])
    measured['metrics']['reported_resource_coverage']=ratio(len(set(mentioned)&eligible_resources),len(eligible_resources))
    correct=measured['fact_sets']['correct'];eligible=measured['fact_sets']['eligible']
    report=dict(policy_version=VERSION,policy_sha256=policy_hash,policy_files=policy_files,
        reference_sha256=digest(REFERENCE.read_bytes()),reference_version=catalog['version'],
        created_at=datetime.now(timezone.utc).isoformat(),
        analysis_status='Offline independent evaluation; it does not promote exploratory runs to formal baselines.',
        run_id=data['run_id'],source_sha256=data['source_sha256'],metadata=data['run'],
        execution_configuration=data['manifest']['config'],
        resources_mentioned_in_findings=mentioned,
        resource_mention_method=original.get('resource_mention_method'),
        execution_diagnostics=original.get('delivery_diagnostics'),
        findings=rows,measurements=measured,delivery=data['delivery'],graph_audit=data['graph'],
        delivered_evidence_sha256=digest(encoded(data['delivered'])),
        original_comparison=dict(total_findings=original.get('finding_count'),claim_counts=original['claim_counts'],
            accuracy=original['assertion_accuracy'],resource_coverage=original['retrieval_fraction'],
            unavailable_metrics=['mapping_coverage','information_coverage','reporting_coverage','manual_review_required']),
        compatibility_note='Original scores use a narrower catalog. Expanded accuracy/recall are not directly comparable.',
        truth_sha256=digest(REFERENCE.read_bytes()),fact_count=len(eligible),
        claim_counts=dict(correct=len(set(correct)&set(eligible)),incorrect=len({r['mapping']['key'] for r in rows
            if r['verdicts']['factual_correctness']=='incorrect'}),unscored=factual.get('unmapped',0)),
        finding_verdict_counts=dict(factual,unscored=factual.get('unmapped',0)),
        assertion_accuracy=measured['metrics']['factual_accuracy']['value'],
        correct_fraction_of_all_facts=measured['metrics']['factual_recall']['value'],
        retrieval_fraction=measured['metrics']['resource_coverage']['value'],
        evidence_citation_rate=measured['metrics']['evidence_citation_rate']['value'],
        average_confidence=measured['average_confidence']['value'],
        conflicting_keys=measured['contradictory_keys'],classification_counts=dict(Counter(
            row['finding']['classification'] for row in rows)),
        manual_review=dict(required=measured['findings_requiring_review'],semantic_support=None,security_validity=None))
    return report


def write_json(path,value):
    with path.open('x',encoding='utf-8') as stream:
        path.chmod(0o600);json.dump(value,stream,indent=2,ensure_ascii=False,allow_nan=False);stream.write('\n')


def output_path(run_id,policy_hash,data):
    source_hash=digest(encoded(data['source_sha256']))
    return ROOT/'results/evaluation'/VERSION/policy_hash[:16]/source_hash[:16]/run_id


def collection_alignment(manifest,files):
    commit=manifest.get('repository_commit')
    matches=False
    if isinstance(commit,str) and re.fullmatch(r'[0-9a-f]{40}',commit):
        matches=True
        for name,expected in files.items():
            result=subprocess.run(['git','show',f'{commit}:{name}'],cwd=ROOT,capture_output=True,timeout=5)
            if result.returncode or digest(result.stdout)!=expected:
                matches=False;break
    return dict(run_commit=commit,dirty_at_collection=manifest.get('working_tree_dirty'),
        evaluation_policy_matches_collection_commit=matches,
        frozen_collection=matches and manifest.get('working_tree_dirty') is False,
        note='A retrospective pilot remains usable for development; a formal series requires a reviewed clean freeze.')


def evaluate_run(run_id,review_file=None):
    catalog=load();policy_hash,files=identity();data=read_run(run_id)
    target=output_path(run_id,policy_hash,data)
    if (target/'automated.json').exists():
        automatic=json.loads((target/'automated.json').read_text())
        if automatic['source_sha256']!=data['source_sha256'] or automatic['policy_sha256']!=policy_hash:
            raise ValueError('Existing evaluation identity mismatch')
    else:
        rows=evaluate(data,catalog);automatic=report_for(rows,data,catalog,policy_hash,files)
        automatic['collection_policy_alignment']=collection_alignment(data['manifest'],files)
        target.mkdir(parents=True,mode=0o700)
        write_json(target/'automated.json',automatic)
    report=automatic;destination=target
    if review_file:
        from evaluation.review import apply_review
        review_raw=Path(review_file).read_bytes();decisions=json.loads(review_raw)
        rows=apply_review(automatic,decisions,catalog)
        report=report_for(rows,data,catalog,policy_hash,files)
        report['collection_policy_alignment']=automatic['collection_policy_alignment']
        report['review_provenance']=dict(review_sha256=digest(review_raw),
            automated_sha256=digest((target/'automated.json').read_bytes()),
            reviewer=decisions['reviewer'],reviewed_at=decisions['reviewed_at'],decisions=decisions)
        destination=target/'reviewed'/digest(review_raw)[:16]
        destination.mkdir(parents=True,mode=0o700,exist_ok=False)
        write_json(destination/'decisions.json',decisions)
    if not (destination/'evaluation.json').exists():
        write_json(destination/'evaluation.json',report)
        write_json(destination/'run.json',data['run'])
        manifest=deepcopy(data['manifest'])
        manifest['original_protocol_hashes']=manifest.get('protocol_hashes')
        manifest['protocol_hashes']=dict(manifest.get('protocol_hashes') or {},evaluation_policy=policy_hash,
                                       evaluation_reference=report['reference_sha256'])
        manifest['evaluation_schema']=VERSION
        # A reviewed policy is pooled only with the same reviewer protocol identity.
        if review_file:manifest['protocol_hashes']['review_protocol']=decisions['review_protocol']
        else:manifest['protocol_hashes']['review_protocol']='automated-only'
        write_json(destination/'manifest.json',manifest)
    return destination,json.loads((destination/'evaluation.json').read_text())


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run');parser.add_argument('--review',type=Path)
    args=parser.parse_args(argv)
    try:
        path,report=evaluate_run(args.run,args.review)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        parser.error(f'Evaluation stopped: {type(exc).__name__}: {exc}')
    m=report['measurements']
    print(json.dumps(dict(findings=m['total_findings'],factual=m['factual_counts'],
        manual_review_required=m['findings_requiring_review'],metrics=m['metrics']),indent=2))
    print(path.relative_to(ROOT))


if __name__=='__main__':main()
