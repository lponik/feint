"""Post-inference output bridge; held-out evaluation is imported only on demand."""
import html
import json
from pathlib import Path
from evaluation.assessment_schema import validate_assessment


def write_report(folder, assessment, observations, metadata):
    validate_assessment(assessment, {o['id'] for o in observations})
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, value in [('assessment', assessment), ('observations', observations),
                        ('metadata', metadata)]:
        (folder / f'{name}.json').write_text(json.dumps(value, indent=2) + '\n')
    lines = ['# Reconnaissance report', '']
    for section, findings in assessment.items():
        lines += ['## ' + section.replace('_', ' '), '']
        if not findings:
            lines += ['No findings reported.', '']
        for finding in findings:
            claim = html.escape(finding['claim']).replace('\n', ' ')
            lines += [f"- {claim} ({finding['classification']}; evidence: " +
                      ', '.join(finding['evidence_ids']) + ')', '']
    (folder / 'assessment.md').write_text('\n'.join(lines))


def evaluate_report(assessment, observations, metadata):
    validate_assessment(assessment, {o['id'] for o in observations})
    from evaluation.legacy_v1_adapter import evaluate
    result = evaluate(assessment, observations, metadata)
    # The inherited adapter projects a synthetic log; disclose actual provenance.
    result['measurement_mode'] = 'strix-recon-host-projection'
    result['actual_http_requests'] = len(observations)
    result['evidence_attribution'] = 'Retrieval only; model delivery and semantic support unverified'
    return result
