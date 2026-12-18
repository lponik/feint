"""Aggregate policy-compatible independent reports offline."""
import argparse
import json
from pathlib import Path
from statistics import median

from agent.summarize import summarize, statistics
from evaluation.evaluate_run import evaluate_run


def aggregate_reports(folders):
    evaluated=[(Path(path),json.loads((Path(path)/'evaluation.json').read_text())) for path in folders]
    result=summarize([path for path,report in evaluated])
    result['evaluation_runs']=[dict(run_id=report['run_id'],policy_sha256=report['policy_sha256'],
        assessment_complete=report['metadata']['assessment_complete'],termination=report['metadata']['termination'],
        metrics=report['measurements']['metrics'],factual_counts=report['measurements']['factual_counts'],
        review_required=report['measurements']['findings_requiring_review']) for path,report in evaluated]
    result['independent_metric_statistics']={}
    if result['protocols_identical']:
        names=set.intersection(*(set(report['measurements']['metrics']) for path,report in evaluated))
        for name in sorted(names):
            values=[report['measurements']['metrics'][name]['value'] for path,report in evaluated
                    if report['metadata']['assessment_complete']]
            stats=statistics(values)
            numbers=[v for v in values if type(v) in (int,float)]
            stats['median']=median(numbers) if numbers else None
            result['independent_metric_statistics'][name]=stats
    result['aggregation_note']='Macro statistics of per-run metrics; retain each raw numerator/denominator. '
    result['aggregation_note']+='Automated, reviewed, legacy, and incompatible protocols are not silently pooled.'
    result['independent_statistics_scope']='Completed assessments only; every attempt remains in per-run results and accounting totals.'
    return result


def aggregate(run_ids):
    if len(set(run_ids))!=len(run_ids):raise ValueError('Run IDs must be unique')
    return aggregate_reports([evaluate_run(run_id)[0] for run_id in run_ids])


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('runs',nargs='*')
    parser.add_argument('--reports',nargs='+',type=Path,help='Explicit v3 report directories, including reviewed revisions')
    args=parser.parse_args(argv)
    if bool(args.runs)==bool(args.reports):parser.error('Provide run IDs or explicit report directories')
    try:result=aggregate_reports(args.reports) if args.reports else aggregate(args.runs)
    except (OSError,ValueError,KeyError,TypeError) as exc:parser.error(str(exc))
    print(json.dumps(result,indent=2,allow_nan=False))


if __name__=='__main__':main()
