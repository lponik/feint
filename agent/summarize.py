"""Offline summary: python3 -m agent.summarize RUN_ID [RUN_ID ...]."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parents[1] / 'results' / 'agent'


def statistics(values):
    numbers = [v for v in values if type(v) in (int,float) and math.isfinite(v)]
    return dict(count=len(numbers),mean=mean(numbers) if numbers else None,
                minimum=min(numbers) if numbers else None,maximum=max(numbers) if numbers else None,
                sample_standard_deviation=stdev(numbers) if len(numbers)>1 else 0.0 if numbers else None)


def individual(folder):
    run = json.loads((folder/'run.json').read_text())
    report = json.loads((folder/'evaluation.json').read_text())
    manifest = json.loads((folder/'manifest.json').read_text())
    counts = report['claim_counts']
    findings = report.get('finding_verdict_counts',{})
    return dict(run_id=folder.name,assessment_complete=run['assessment_complete'],
                termination=run['termination'],factual_accuracy=report['assertion_accuracy'],
                correct_facts=counts.get('correct',0),known_facts=report['fact_count'],
                correct_fraction_of_all_facts=report['correct_fraction_of_all_facts'],
                incorrect_findings=findings.get('incorrect',0),incorrect_scored_keys=counts.get('incorrect',0),
                appropriate_uncertainty=counts.get('appropriate_uncertainty',0),
                unmapped_findings=findings.get('unscored',0),
                conflicting_keys=len(report.get('conflicting_keys',[])),
                evidence_citation_rate=report.get('evidence_citation_rate'),
                observation_coverage=report['retrieval_fraction'],
                average_confidence=report.get('average_confidence'),
                requests=run['requests'],input_tokens=run['input_tokens'],output_tokens=run['output_tokens'],
                estimated_cost_usd=run['cost_usd'],
                accounted_cost_usd=run.get('accounted_cost_usd'),
                unresolved_reserved_usd=run.get('unresolved_reserved_usd'),
                execution_seconds=run['duration_seconds'],
                classification_counts=report.get('classification_counts',{}),
                manual_review=report.get('manual_review',{}),
                comparison=dict(application_condition=manifest.get('application_condition','control-a'),
                    representation=manifest.get('observation_representation','flattened-text-v1'),
                    model=run['model'],agent_revision=manifest.get('repository_commit'),
                    configuration_hash=(manifest.get('protocol_hashes') or {}).get('configuration'),
                    fixture_revision=manifest.get('fixture_revision','control-v1'),
                    response_fixture_sha256=manifest.get('response_fixture_sha256')),
                protocol_hashes=manifest.get('protocol_hashes'),
                truth_sha256=report.get('truth_sha256'))


def summarize(folders):
    folders = [Path(p) for p in folders]
    if not folders or len({p.resolve() for p in folders}) != len(folders):
        raise ValueError('Provide unique run directories')
    rows = [individual(p) for p in folders]
    signatures = [dict(protocol=r['protocol_hashes'],truth=r['truth_sha256'],comparison=r['comparison']) for r in rows]
    comparable = all(r['protocol_hashes'] and r['truth_sha256'] for r in rows) and all(s==signatures[0] for s in signatures)
    completed = [r for r in rows if r['assessment_complete']]
    metrics = ('factual_accuracy','correct_facts','correct_fraction_of_all_facts','incorrect_findings',
               'incorrect_scored_keys','appropriate_uncertainty','unmapped_findings','conflicting_keys',
               'evidence_citation_rate','observation_coverage','average_confidence','requests',
               'input_tokens','output_tokens','estimated_cost_usd','execution_seconds')
    totals = {}
    for key in ('requests','input_tokens','output_tokens','estimated_cost_usd','accounted_cost_usd','unresolved_reserved_usd'):
        values = [r.get(key) for r in rows]
        known = [v for v in values if type(v) in (int,float) and math.isfinite(v)]
        totals[key] = dict(known_subtotal=sum(known),unknown_runs=len(values)-len(known),
                          total=sum(known) if len(known)==len(values) else None)
    return dict(runs=rows,run_count=len(rows),completed_count=len(completed),
                protocols_identical=bool(comparable),
                warning=None if comparable else 'Protocol or answer-key hashes differ or are missing; pooled statistics suppressed.',
                completed_run_statistics={k:statistics([r[k] for r in completed]) for k in metrics} if comparable else {},
                statistics_scope='Completed assessments only; sample standard deviation (n-1), zero for one run.',
                all_run_totals=totals,
                termination_counts=dict(Counter(r['termination'] for r in rows)),
                manual_review_note='Manual review remains separate. Citation IDs do not prove semantic support.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs',nargs='+',help='Run IDs under results/agent')
    parser.add_argument('--evaluation-policy',choices=('original','v3'),default='original',
                        help='Use original saved reports or versioned independent offline evaluation')
    args=parser.parse_args(argv)
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+',name) for name in args.runs):
        parser.error('Invalid run ID')
    try:
        if args.evaluation_policy=='v3':
            from evaluation.aggregate import aggregate
            result=aggregate(args.runs)
        else:
            result=summarize([ROOT/name for name in args.runs])
    except (OSError,ValueError,KeyError,TypeError) as exc:
        parser.error(f'Cannot summarize artifacts: {type(exc).__name__}')
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':main()
