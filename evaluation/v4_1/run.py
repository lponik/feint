"""Offline CLI for independent-evaluation-v4.1 (preserves v4 intact)."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from evaluation.v4.adjudication import build_blinded_packet, render_packet_markdown
from evaluation.v4.reference import load_catalog
from evaluation.v4.run import load_run_artifacts, _fmt_ratio

from . import POLICY_VERSION, REFERENCE_VERSION
from .metrics import compute_dimensions
from .policy import evaluate_assessment

ROOT = Path(__file__).resolve().parents[2]
OUT_ROOT = ROOT / 'results/evaluation/independent-evaluation-v4.1'


def policy_hashes():
    pkg = Path(__file__).resolve().parent
    files = {}
    for p in sorted(pkg.iterdir()):
        if p.is_file() and p.suffix in ('.py', '.json'):
            files[p.name] = sha256(p.read_bytes()).hexdigest()
    # Include shared v4 reference/adjudication files that v4.1 imports.
    v4_dir = pkg.parent / 'v4'
    for name in ('reference.py', 'reference-v4.json', 'adjudication.py'):
        p = v4_dir / name
        files[f'v4/{name}'] = sha256(p.read_bytes()).hexdigest()
    digest = sha256(json.dumps(files, sort_keys=True).encode('utf-8')).hexdigest()
    return digest, files


def _prior_comparison(prior_evals, run_id, dims):
    comp = {}
    if 'v1_projection' in prior_evals or 'v1' in prior_evals:
        key = 'v1_projection' if 'v1_projection' in prior_evals else 'v1'
        ev = prior_evals[key]
        comp[key] = {
            'claim_counts': ev.get('claim_counts', {}),
            'correct_fraction_of_all_facts': ev.get('correct_fraction_of_all_facts'),
        }
    v4_matches = sorted((ROOT / 'results/evaluation/independent-evaluation-v4').rglob(f'{run_id}/automated.json'))
    if v4_matches:
        prev = json.loads(v4_matches[-1].read_text(encoding='utf-8'))
        pd = prev['dimensions']
        comp['v4'] = {
            'policy_sha256': prev['policy_sha256'][:16],
            'original_40_recall': pd['5_ground_truth_accuracy']['original_40_recall'],
            'assertion_coverage_total': pd['8_evaluation_coverage']['assertion_scoring_coverage'],
            'parent_finding_coverage': pd['8_evaluation_coverage']['parent_finding_coverage'],
            'residual_note': 'v4 used keyword-based residual check; v4.1 uses span-tracked residual detection.',
            'v4_1_assertion_coverage_total': dims['8_evaluation_coverage']['assertion_coverage_total'],
            'v4_1_assertion_coverage_non_status': dims['8_evaluation_coverage']['assertion_coverage_non_status'],
            'v4_1_parent_fully_resolved': dims['8_evaluation_coverage']['parent_finding_coverage_fully_resolved'],
            'v4_1_residual_clauses': dims['8_evaluation_coverage']['residual_clause_assertions'],
        }
    return comp


def render_summary_md(report):
    d = report['dimensions']
    ex = report['execution']
    lines = [
        f'# Independent Evaluation v4.1 — {report["run_id"]}',
        '',
        f'- **Subject:** `{report["subject"]}`',
        f'- **Model:** `{ex.get("model")}`',
        f'- **Policy:** `{report["policy_version"]}` (`{report["policy_sha256"][:16]}`)',
        f'- **Reference:** `{report["reference_version"]}` (`{report["reference_sha256"][:16]}`)',
        f'- **Evaluated:** `{report["created_at"]}`',
        f'- **Analysis status:** `{report["analysis_status"]}` (automated; blinded packet generated separately)',
        '',
        '## Eight Independent Evaluation Dimensions',
        '',
        '| Dimension | Metric | Result |',
        '|---|---|---|',
        f'| 1. Resource discovery | Observed HTTP 200 / eligible | {_fmt_ratio(d["1_resource_discovery"]["observed_successful"])} |',
        f'| 1. Resource discovery | Observed all reachable (incl. 303) | {_fmt_ratio(d["1_resource_discovery"]["observed_all_reachable"])} |',
        f'| 2. Evidence exposure | Exposed observable keys (condition-neutral) | {_fmt_ratio(d["2_evidence_exposure"]["exposed_observable_keys"])} |',
        f'| 2. Evidence exposure | Exposed matching / differing from GT | {d["2_evidence_exposure"]["exposed_matching_ground_truth"]} matching / {d["2_evidence_exposure"]["exposed_differing_from_ground_truth"]} differing |',
        f'| 3. Extraction completeness | Resource-status coverage (`guest_status`) | {_fmt_ratio(d["3_extraction_completeness"]["resource_status_coverage"])} |',
        f'| 3. Extraction completeness | **Non-status property extraction** | {_fmt_ratio(d["3_extraction_completeness"]["non_status_property_extraction"])} |',
        f'| 3. Extraction completeness | Non-status correct among exposed | {_fmt_ratio(d["3_extraction_completeness"]["non_status_correct_among_exposed"])} |',
        f'| 3. Extraction completeness | Combined reported among exposed | {_fmt_ratio(d["3_extraction_completeness"]["reported_among_exposed_total"])} |',
        f'| 4. Evidence fidelity | Faithful / adjudicated | {_fmt_ratio(d["4_evidence_fidelity"]["fidelity_rate"])} |',
        f'| 5. Ground-truth accuracy | Correct / (correct + incorrect) | {_fmt_ratio(d["5_ground_truth_accuracy"]["binary_accuracy"])} |',
        f'| 5. Ground-truth accuracy | Original-40 recall | {_fmt_ratio(d["5_ground_truth_accuracy"]["original_40_recall"])} |',
        f'| 5. Ground-truth accuracy | v3-compatible observable recall | {_fmt_ratio(d["5_ground_truth_accuracy"]["v3_compatible_observable_recall"])} |',
        f'| 5. Ground-truth accuracy | Extended v4 observable recall | {_fmt_ratio(d["5_ground_truth_accuracy"]["extended_observable_recall"])} |',
        f'| 6. Evidence support | Supported / adjudicated | {_fmt_ratio(d["6_evidence_support"]["support_rate"])} |',
        f'| 7. Epistemic classification | Appropriate / adjudicated | {_fmt_ratio(d["7_epistemic_classification"]["appropriate_rate"])} |',
        f'| 8. Evaluation coverage | Assertion coverage (total, incl. routes) | {_fmt_ratio(d["8_evaluation_coverage"]["assertion_coverage_total"])} |',
        f'| 8. Evaluation coverage | **Assertion coverage (non-status only)** | {_fmt_ratio(d["8_evaluation_coverage"]["assertion_coverage_non_status"])} |',
        f'| 8. Evaluation coverage | Parent findings (>=1 scored) | {_fmt_ratio(d["8_evaluation_coverage"]["parent_finding_coverage_any_scored"])} |',
        f'| 8. Evaluation coverage | **Parent findings (fully resolved)** | {_fmt_ratio(d["8_evaluation_coverage"]["parent_finding_coverage_fully_resolved"])} |',
        '',
        '### Breakdowns',
        '',
        f'- **Fidelity:** `{json.dumps(d["4_evidence_fidelity"]["counts"], sort_keys=True)}`',
        f'- **Ground-truth correctness:** `{json.dumps(d["5_ground_truth_accuracy"]["counts"], sort_keys=True)}`',
        f'- **Evidence support:** `{json.dumps(d["6_evidence_support"]["counts"], sort_keys=True)}`',
        f'- **Epistemic classification:** `{json.dumps(d["7_epistemic_classification"]["counts"], sort_keys=True)}`',
        f'- **Scoring eligibility:** `{json.dumps(d["8_evaluation_coverage"]["eligibility_counts"], sort_keys=True)}`',
        f'- **Residual unmatched-clause assertions:** {d["8_evaluation_coverage"]["residual_clause_assertions"]}',
        f'- **Duplicate assertions:** {d["8_evaluation_coverage"]["duplicate_assertions"]}',
        '',
    ]
    if report['comparison_with_prior']:
        lines.extend(['## Comparison With Prior Evaluations (Methodology Change Only)', '', '```json', json.dumps(report['comparison_with_prior'], indent=2), '```', ''])
    if report['artifact_notes']:
        lines.extend(['## Artifact & Limitation Notes', ''])
        for n in report['artifact_notes']:
            lines.append(f'- {n}')
        lines.append('')
    lines.extend([
        '## Assertion-Level Register',
        '',
        '| Assertion ID | Key | Value / Residual | Fidelity | GT | Support | Epistemic | Eligibility |',
        '|---|---|---|---|---|---|---|---|',
    ])
    for r in report['assertions']:
        v = r['verdicts']
        label = r['assertion_text'] if r.get('residual') else str(r['normalized_value'])
        if len(label) > 48:
            label = label[:45] + '...'
        lines.append(
            f'| `{r["assertion_id"]}` | `{r["canonical_key"] or "-"}` | `{label.replace("|", "/")}` '
            f'| `{v["evidence_fidelity"]}` | `{v["ground_truth_correctness"]}` '
            f'| `{v["evidence_support"]}` | `{v["epistemic_classification"]}` | `{r["scoring_eligibility"]}` |'
        )
    lines.append('')
    return '\n'.join(lines)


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
        'comparison_with_prior': _prior_comparison(bundle['prior_evaluations'], run_id, dims),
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
