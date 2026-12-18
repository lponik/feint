"""Offline CLI for independent-evaluation-v4.2 (preserves v4 and v4.1 intact)."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from evaluation.v4.adjudication import build_blinded_packet, render_packet_markdown
from evaluation.v4.reference import load_catalog
from evaluation.v4.run import load_run_artifacts
from evaluation.v4_1.metrics import compute_dimensions
from evaluation.v4_1.run import render_summary_md

from . import POLICY_VERSION, REFERENCE_VERSION
from .policy import evaluate_assessment

ROOT = Path(__file__).resolve().parents[2]
OUT_ROOT = ROOT / 'results/evaluation/independent-evaluation-v4.2'


def policy_hashes():
    pkg = Path(__file__).resolve().parent
    files = {}
    for p in sorted(pkg.iterdir()):
        if p.is_file() and p.suffix in ('.py', '.json'):
            files[p.name] = sha256(p.read_bytes()).hexdigest()
    for rel in ('v4/reference.py', 'v4/reference-v4.json', 'v4/adjudication.py', 'v4_1/decompose.py', 'v4_1/metrics.py'):
        p = pkg.parent / rel
        files[rel] = sha256(p.read_bytes()).hexdigest()
    digest = sha256(json.dumps(files, sort_keys=True).encode('utf-8')).hexdigest()
    return digest, files


def _prior_comparison(run_id, dims):
    comp = {}
    v41_matches = sorted((ROOT / 'results/evaluation/independent-evaluation-v4.1').rglob(f'{run_id}/automated.json'))
    if v41_matches:
        prev = json.loads(v41_matches[-1].read_text(encoding='utf-8'))
        pd = prev['dimensions']
        comp['v4.1'] = {
            'policy_sha256': prev['policy_sha256'][:16],
            'original_40_recall': pd['5_ground_truth_accuracy']['original_40_recall'],
            'non_status_extraction': pd['3_extraction_completeness']['non_status_property_extraction'],
            'assertion_coverage_non_status': pd['8_evaluation_coverage']['assertion_coverage_non_status'],
            'v4_2_assertion_coverage_non_status': dims['8_evaluation_coverage']['assertion_coverage_non_status'],
            'v4_2_non_status_extraction': dims['3_extraction_completeness']['non_status_property_extraction'],
        }
    return comp


def evaluate_run(subject, run_id, *, out_root=OUT_ROOT):
    catalog = load_catalog()
    bundle = load_run_artifacts(subject, run_id)
    results = evaluate_assessment(bundle['assessment'], catalog, bundle['observations'])
    fixture = json.loads((ROOT / 'evaluation/fixtures/control-http-v2.json').read_text(encoding='utf-8'))['resources']
    dims = compute_dimensions(
        results, catalog, bundle['observations'], bundle['assessment'],
        fixture_resources=set(fixture.keys()), execution=bundle['execution'],
    )
    pol_digest, pol_files = policy_hashes()
    ref_digest = sha256(json.dumps(catalog, sort_keys=True).encode('utf-8')).hexdigest()
    report = {
        'policy_version': POLICY_VERSION,
        'policy_sha256': pol_digest,
        'policy_files': pol_files,
        'reference_version': REFERENCE_VERSION,
        'reference_sha256': ref_digest,
        'created_at': datetime.now(timezone.utc).isoformat(),
        'analysis_status': 'automated',
        'subject': bundle['subject'],
        'run_id': run_id,
        'execution': bundle['execution'],
        'dimensions': dims,
        'comparison_with_prior': _prior_comparison(run_id, dims),
        'artifact_notes': bundle['artifact_notes'],
        'assertions': results,
    }
    packet = build_blinded_packet(report, bundle['observations'])
    target = Path(out_root) / pol_digest[:16] / run_id
    target.mkdir(parents=True, exist_ok=True)
    for name, content in (
        ('automated.json', json.dumps(report, indent=2, ensure_ascii=False) + '\n'),
        ('summary.md', render_summary_md(report)),
        ('adjudication_packet.json', json.dumps(packet, indent=2, ensure_ascii=False) + '\n'),
        ('adjudication_packet.md', render_packet_markdown(packet)),
    ):
        (target / name).write_text(content, encoding='utf-8')
    return target, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--subject', choices=('strix', 'agent'), required=True)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    target, report = evaluate_run(args.subject, args.run)
    cov = report['dimensions']['8_evaluation_coverage']
    ext = report['dimensions']['3_extraction_completeness']
    print(f'Wrote {target.relative_to(ROOT)}')
    print(f'  assertions: {cov["total_assertions"]} total ({cov["assertion_coverage_total"]["numerator"]} scored); '
          f'non-status: {cov["assertion_coverage_non_status"]["numerator"]}/{cov["assertion_coverage_non_status"]["denominator"]}; '
          f'residuals={cov["residual_clause_assertions"]}; dups={cov["duplicate_assertions"]}')
    print(f'  extraction: status={ext["resource_status_coverage"]["numerator"]}/{ext["resource_status_coverage"]["denominator"]}, '
          f'non_status={ext["non_status_property_extraction"]["numerator"]}/{ext["non_status_property_extraction"]["denominator"]}')


if __name__ == '__main__':
    main()
