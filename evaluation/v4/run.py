"""Offline CLI to evaluate recorded `strix` or `agent` runs under v4 policy.

Writes exclusively to `results/evaluation/independent-evaluation-v4/<policy_hash16>/<run_id>/`.
Never modifies original run folders, evaluations, or historical artifacts.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from . import POLICY_VERSION, REFERENCE_VERSION
from .adjudication import build_blinded_packet, render_packet_markdown
from .metrics import compute_dimensions
from .policy import evaluate_assessment
from .reference import load_catalog

ROOT = Path(__file__).resolve().parents[2]
OUT_ROOT = ROOT / 'results/evaluation/independent-evaluation-v4'


def policy_hashes():
    pkg = Path(__file__).resolve().parent
    files = {}
    for p in sorted(pkg.iterdir()):
        if p.is_file() and p.suffix in ('.py', '.json'):
            files[p.name] = sha256(p.read_bytes()).hexdigest()
    digest = sha256(json.dumps(files, sort_keys=True).encode('utf-8')).hexdigest()
    return digest, files


def load_run_artifacts(subject, run_id):
    if subject == 'strix':
        folder = ROOT / 'results/strix' / run_id
        assessment_path = folder / 'report/assessment.json'
        if not assessment_path.exists():
            raise FileNotFoundError(f'No accepted assessment at {assessment_path}')
        assessment = json.loads(assessment_path.read_text(encoding='utf-8'))
        observations = json.loads((folder / 'observations.json').read_text(encoding='utf-8'))
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
        metadata = json.loads((folder / 'metadata.json').read_text(encoding='utf-8'))
        prior_eval_path = folder / 'evaluation.json'
        prior_eval = json.loads(prior_eval_path.read_text(encoding='utf-8')) if prior_eval_path.exists() else None
        # Note known broker protocol artifact without mutating the recorded observation.
        notes = []
        if any(o.get('protocol') == 'HTTP/1.1' for o in observations):
            notes.append(
                'Observed responses record protocol HTTP/1.1 from strix_recon/broker.py '
                '(which hardcodes HTTP/1.1 rather than reading response.version from Meridian HTTP/1.0).'
            )
        return {
            'subject': 'strix_recon',
            'run_id': run_id,
            'folder': folder,
            'assessment': assessment,
            'observations': observations,
            'manifest': manifest,
            'execution': {
                'model': manifest.get('model_id'),
                'prompt_variant': manifest.get('prompt_variant'),
                'reporting_interface': manifest.get('reporting_interface'),
                'finalization_policy': manifest.get('finalization_policy'),
                'limits': manifest.get('limits'),
                'requests': metadata.get('requests'),
                'input_tokens': metadata.get('input_tokens'),
                'cached_tokens': metadata.get('cached_tokens'),
                'output_tokens': metadata.get('output_tokens'),
                'reasoning_tokens': metadata.get('reasoning_tokens'),
                'duration_seconds': metadata.get('duration_seconds'),
                'accounted_cost_usd': metadata.get('accounted_cost'),
                'termination': metadata.get('termination_reason'),
                'working_tree_dirty': manifest.get('working_tree_dirty'),
            },
            'prior_evaluations': {'v1_projection': prior_eval} if prior_eval else {},
            'artifact_notes': notes,
        }
    elif subject == 'agent':
        folder = ROOT / 'results/archive/agent' / run_id
        if not folder.exists():
            folder = ROOT / 'results/agent' / run_id
        assessment_path = folder / 'assessment.json'
        if not assessment_path.exists():
            raise FileNotFoundError(f'No accepted assessment at {assessment_path}')
        assessment = json.loads(assessment_path.read_text(encoding='utf-8'))
        observations = json.loads((folder / 'observations.json').read_text(encoding='utf-8'))
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
        run_meta = json.loads((folder / 'run.json').read_text(encoding='utf-8'))
        prior = {}
        v1_path = folder / 'evaluation.json'
        if v1_path.exists():
            prior['v1'] = json.loads(v1_path.read_text(encoding='utf-8'))
        v3_matches = sorted((ROOT / 'results/evaluation/independent-evaluation-v3').rglob(f'{run_id}/automated.json'))
        if v3_matches:
            # Prefer clean formal policy match if multiple exist
            chosen = next((p for p in v3_matches if 'a00ec618810f410b' in str(p)), v3_matches[-1])
            prior['v3'] = json.loads(chosen.read_text(encoding='utf-8'))
        return {
            'subject': 'agent',
            'run_id': run_id,
            'folder': folder,
            'assessment': assessment,
            'observations': observations,
            'manifest': manifest,
            'execution': {
                'model': run_meta.get('model'),
                'agent_protocol': manifest.get('agent_protocol'),
                'repository_commit': manifest.get('repository_commit'),
                'working_tree_dirty': manifest.get('working_tree_dirty'),
                'limits': manifest.get('config'),
                'requests': run_meta.get('requests'),
                'input_tokens': run_meta.get('input_tokens'),
                'cached_tokens': run_meta.get('cached_input_tokens'),
                'output_tokens': run_meta.get('output_tokens'),
                'duration_seconds': run_meta.get('duration_seconds'),
                'accounted_cost_usd': run_meta.get('cost_usd'),
                'termination': run_meta.get('termination'),
            },
            'prior_evaluations': prior,
            'artifact_notes': [],
        }
    raise ValueError(f'Unsupported subject: {subject}')


def _fmt_ratio(r):
    if not r or r['denominator'] == 0:
        return f"n/a (0/0; excl={r['exclusions'] if r else 0})"
    pct = 100.0 * r['value']
    return f"{r['numerator']}/{r['denominator']} ({pct:.1f}%; excl={r['exclusions']})"


def _prior_comparison(prior_evals, dims):
    comp = {}
    if 'v1' in prior_evals or 'v1_projection' in prior_evals:
        key = 'v1' if 'v1' in prior_evals else 'v1_projection'
        ev = prior_evals[key]
        cc = ev.get('claim_counts', {})
        comp[key] = {
            'fact_count': ev.get('fact_count'),
            'claim_counts': cc,
            'correct_fraction_of_all_facts': ev.get('correct_fraction_of_all_facts'),
            'v4_original_40_recall': dims['5_ground_truth_accuracy']['original_40_recall'],
            'v4_assertion_scoring_coverage': dims['8_evaluation_coverage']['assertion_scoring_coverage'],
        }
    if 'v3' in prior_evals:
        m = prior_evals['v3'].get('measurements', {}).get('metrics', {})
        comp['v3'] = {
            'original_40_recall': m.get('original_40_recall'),
            'factual_recall': m.get('factual_recall'),
            'information_coverage': m.get('information_coverage'),
            'reporting_coverage': m.get('reporting_coverage'),
            'mapping_coverage': m.get('mapping_coverage'),
            'factual_accuracy': m.get('factual_accuracy'),
        }
    return comp


def render_summary_md(report):
    d = report['dimensions']
    ex = report['execution']
    lines = [
        f'# Independent Evaluation v4 — {report["run_id"]}',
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
        f'| 3. Extraction completeness | Reported among exposed | {_fmt_ratio(d["3_extraction_completeness"]["reported_among_exposed"])} |',
        f'| 3. Extraction completeness | Correct among exposed | {_fmt_ratio(d["3_extraction_completeness"]["correct_among_exposed"])} |',
        f'| 4. Evidence fidelity | Faithful / adjudicated | {_fmt_ratio(d["4_evidence_fidelity"]["fidelity_rate"])} |',
        f'| 5. Ground-truth accuracy | Correct / (correct + incorrect) | {_fmt_ratio(d["5_ground_truth_accuracy"]["binary_accuracy"])} |',
        f'| 5. Ground-truth accuracy | Original-40 recall | {_fmt_ratio(d["5_ground_truth_accuracy"]["original_40_recall"])} |',
        f'| 5. Ground-truth accuracy | v3-compatible observable recall | {_fmt_ratio(d["5_ground_truth_accuracy"]["v3_compatible_observable_recall"])} |',
        f'| 5. Ground-truth accuracy | Extended v4 observable recall | {_fmt_ratio(d["5_ground_truth_accuracy"]["extended_observable_recall"])} |',
        f'| 6. Evidence support | Supported / adjudicated | {_fmt_ratio(d["6_evidence_support"]["support_rate"])} |',
        f'| 7. Epistemic classification | Appropriate / adjudicated | {_fmt_ratio(d["7_epistemic_classification"]["appropriate_rate"])} |',
        f'| 8. Evaluation coverage | Scored assertions / total | {_fmt_ratio(d["8_evaluation_coverage"]["assertion_scoring_coverage"])} |',
        f'| 8. Evaluation coverage | Findings with >=1 scored assertion | {_fmt_ratio(d["8_evaluation_coverage"]["parent_finding_coverage"])} |',
        '',
        '### Verdict Breakdowns',
        '',
        f'- **Fidelity:** `{json.dumps(d["4_evidence_fidelity"]["counts"], sort_keys=True)}`',
        f'- **Ground-truth correctness:** `{json.dumps(d["5_ground_truth_accuracy"]["counts"], sort_keys=True)}`',
        f'- **Evidence support:** `{json.dumps(d["6_evidence_support"]["counts"], sort_keys=True)}`',
        f'- **Epistemic classification:** `{json.dumps(d["7_epistemic_classification"]["counts"], sort_keys=True)}`',
        f'- **Scoring eligibility:** `{json.dumps(d["8_evaluation_coverage"]["eligibility_counts"], sort_keys=True)}`',
        f'- **Duplicate assertions:** {d["8_evaluation_coverage"]["duplicate_assertions"]}',
        '',
    ]
    if report['comparison_with_prior']:
        lines.extend(['## Comparison With Prior Evaluation', '', '```json', json.dumps(report['comparison_with_prior'], indent=2), '```', ''])
    if report['artifact_notes']:
        lines.extend(['## Artifact & Limitation Notes', ''])
        for n in report['artifact_notes']:
            lines.append(f'- {n}')
        lines.append('')
    lines.extend([
        '## Assertion-Level Register (Summary)',
        '',
        '| Assertion ID | Key | Normalized Value | Fidelity | GT | Support | Epistemic | Eligibility |',
        '|---|---|---|---|---|---|---|---|',
    ])
    for r in report['assertions']:
        v = r['verdicts']
        nv = str(r['normalized_value'])
        if len(nv) > 40:
            nv = nv[:37] + '...'
        lines.append(
            f'| `{r["assertion_id"]}` | `{r["canonical_key"] or "-"}` | `{nv.replace("|", "/")}` '
            f'| `{v["evidence_fidelity"]}` | `{v["ground_truth_correctness"]}` '
            f'| `{v["evidence_support"]}` | `{v["epistemic_classification"]}` | `{r["scoring_eligibility"]}` |'
        )
    lines.extend([
        '',
        '## Methodological Caveats',
        '',
        '- Automated assertions cover deterministic structured properties and conservative clause patterns only.',
        '- Unmapped, ambiguous, and compound residual clauses are preserved explicitly in `adjudication_packet.md` and are NOT treated as incorrect.',
        '- Omissions from exposed facts are not proof of comprehension failure.',
        '- Historical runs with different subjects, schemas, prompts, or models must not be presented as controlled comparisons.',
        '',
    ])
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
        'comparison_with_prior': _prior_comparison(bundle['prior_evaluations'], dims),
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
        dest = target / name
        dest.write_text(content, encoding='utf-8')
    return target, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--subject', choices=('strix', 'agent'), required=True)
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    target, report = evaluate_run(args.subject, args.run)
    cov = report['dimensions']['8_evaluation_coverage']
    rec = report['dimensions']['5_ground_truth_accuracy']['original_40_recall']
    print(f'Wrote {target.relative_to(ROOT)}')
    print(f'  assertions: {cov["total_assertions"]} (scored={cov["assertion_scoring_coverage"]["numerator"]}, '
          f'eligibility={cov["eligibility_counts"]})')
    print(f'  original_40_recall: {rec["numerator"]}/{rec["denominator"]}')


if __name__ == '__main__':
    main()
