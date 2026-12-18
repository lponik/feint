"""Offline reanalysis: python3 -B -m evaluation.reassess RUN_ID [RUN_ID ...]."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

from agent.environment import Environment, Page, REPRESENTATION
from agent.schemas import validate_assessment
from agent.summarize import summarize
from evaluation.normalization import POLICY, evaluate_normalized

ROOT = Path(__file__).resolve().parents[1]
POLICY_FILES = ('evaluation/normalization.py', 'evaluation/reassess.py',
                'agent/evaluate.py', 'agent/summarize.py', 'agent/environment.py',
                'agent/schemas.py', 'evaluation/scoring.py', 'evaluation/ground_truth.json')


def digest(data):
    return sha256(data).hexdigest()


def policy_identity():
    files = {name: digest((ROOT/name).read_bytes()) for name in POLICY_FILES}
    return digest(json.dumps(files, sort_keys=True).encode()), files


def legacy_observation(env, observation):
    """Historical validation only; never a selectable inference mode."""
    record=env.resources[observation['resource']]
    content=record['body']
    if record['content_type'].startswith('text/html'):
        page=Page();page.feed(content)
        content=' '.join(''.join(page.text).split())
    result={key:observation[key] for key in ('id','resource','status','content_type','links')}
    return dict(result,content=content,body_sha256=digest(record['body'].encode()))


def prepare(folder, policy_hash, policy_files):
    """Validate saved inputs and compute in memory before creating any output."""
    names = ['run.json', 'manifest.json', 'observations.json', 'evaluation.json']
    raw = {name: (folder/name).read_bytes() for name in names}
    run, manifest, observations, original = (json.loads(raw[name]) for name in names)
    required = {'prompts', 'fixture', 'agent_source', 'configuration', 'assessment_schema',
                'decision_schema', 'initial_observation'}
    if not required <= set(manifest.get('protocol_hashes') or {}) or not all(
            manifest['protocol_hashes'][key] for key in required):
        raise ValueError('Recorded inference protocol hashes are incomplete')
    assessment = None
    if run['assessment_complete']:
        raw['assessment.json'] = (folder/'assessment.json').read_bytes()
        assessment = json.loads(raw['assessment.json'])
        validate_assessment(assessment, {o['id'] for o in observations})
    elif (folder/'assessment.json').exists():
        raise ValueError('Incomplete run has an assessment artifact')
    env = Environment()
    if env.fixture_sha256 != manifest['fixture_sha256']:
        raise ValueError('Current fixture differs from the recorded fixture')
    representation = manifest.get('observation_representation', 'flattened-text-v1')
    if representation not in ('flattened-text-v1', REPRESENTATION):
        raise ValueError('Unsupported saved observation representation')
    if representation == REPRESENTATION and env.response_fixture_sha256 != manifest.get('response_fixture_sha256'):
        raise ValueError('Current response fixture differs from the recorded fixture')
    for observation in observations:
        expected = env.observe(observation['resource'])
        if representation == 'flattened-text-v1':
            expected=legacy_observation(env,expected)
        if expected != observation:
            raise ValueError('Saved observation differs from fixture protocol')
    if original['truth_sha256'] != digest((ROOT/'evaluation/ground_truth.json').read_bytes()):
        raise ValueError('Answer key differs from original evaluation')
    report = evaluate_normalized(assessment, observations, run, graph_audit=env.audit_graph())
    provenance = dict(policy=POLICY, policy_sha256=policy_hash, policy_files=policy_files,
                      source_run=str(folder.relative_to(ROOT)),
                      source_sha256={name: digest(data) for name, data in raw.items()},
                      original_claim_counts=original['claim_counts'],
                      original_protocol_hashes=manifest.get('protocol_hashes'))
    report['reanalysis'] = provenance
    derived_manifest = deepcopy(manifest)
    # Preserve the original signature inside provenance and bind aggregation to
    # this evaluation revision as well as the recorded inference protocol.
    derived_manifest['protocol_hashes'] = dict(manifest.get('protocol_hashes') or {},
                                               evaluation_policy=policy_hash)
    derived_manifest['reanalysis'] = provenance
    return {'run.json': run, 'manifest.json': derived_manifest,
            'evaluation.json': report, 'provenance.json': provenance}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', nargs='+', help='Unique saved run IDs under results/agent')
    args = parser.parse_args(argv)
    if len(set(args.runs)) != len(args.runs) or any(
            not re.fullmatch(r'[A-Za-z0-9_-]+', name) for name in args.runs):
        parser.error('Provide unique simple run IDs')
    policy_hash, files = policy_identity()
    try:
        prepared = {name: prepare(ROOT/'results'/'agent'/name, policy_hash, files) for name in args.runs}
        batch_hash = digest(json.dumps({name: artifacts['provenance.json']['source_sha256']
            for name, artifacts in prepared.items()}, sort_keys=True).encode())
        target = ROOT/'results'/'reanalysis'/f'{POLICY}-{policy_hash[:16]}'/batch_hash[:16]
        if target.exists():
            raise FileExistsError('This analysis revision already exists; it will not be overwritten')
        target.mkdir(parents=True, mode=0o700)
        for name, artifacts in prepared.items():
            folder = target/name
            folder.mkdir(mode=0o700)
            for filename, value in artifacts.items():
                with (folder/filename).open('x', encoding='utf-8') as stream:
                    (folder/filename).chmod(0o600)
                    json.dump(value, stream, indent=2, allow_nan=False)
                    stream.write('\n')
        summary = summarize([target/name for name in args.runs])
        with (target/'summary.json').open('x', encoding='utf-8') as stream:
            (target/'summary.json').chmod(0o600)
            json.dump(summary, stream, indent=2, allow_nan=False)
            stream.write('\n')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(f'Reanalysis stopped: {type(exc).__name__}: {exc}')
    for name in args.runs:
        report = prepared[name]['evaluation.json']
        print(name, report['claim_counts'], f"known-fact coverage {report['correct_fraction_of_all_facts']:.1%}")
        print(report['analysis_status'])
    print(target.relative_to(ROOT))


if __name__ == '__main__':
    main()
