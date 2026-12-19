"""Deterministic preliminary assessment presentation; no model or evaluator calls."""
import argparse
import hashlib
import html
import json
import os
from pathlib import Path

from evaluation.assessment_schema import validate_assessment

LABELS = {'observed': 'Reported observation', 'inferred': 'Subject inference — requires verification',
          'unknown': 'Unverified / unknown'}
GROUPS = (
    ('Security-relevant observations', ('security_relevant_observations',)),
    ('Operational concerns and context', ('operational_information',)),
    ('Access and authentication', ('authentication_observations',)),
    ('Application and attack-surface overview', ('application_overview', 'technology_identification')),
    ('Resource and service inventory', ('observed_resources', 'service_inventory')),
    ('Verification limitations', ('unverified_assumptions',)),
)


def safe(value):
    """Keep source strings as inert Markdown text, including multiline payloads."""
    text = html.escape(str(value), quote=False)
    for char in '\\`*_{}[]()#+.!|>-':
        text = text.replace(char, '\\' + char)
    return text.replace('\r', '').replace('\n', '<br>')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render(assessment, observations, *, assessment_link, evidence_link, title):
    ids = [o['id'] for o in observations]
    if len(ids) != len(set(ids)):
        raise ValueError('Duplicate observation IDs')
    validate_assessment(assessment, set(ids))
    lines = [f'# {safe(title)}', '', '## Executive summary', '',
             'Preliminary reconnaissance based on the supplied assessment and HTTP evidence. '
             'Items below retain the subject’s conclusions; “reported observation” is its classification, '
             'not independent confirmation. Potential concerns require analyst verification. '
             'This renderer makes no determination that a vulnerability is confirmed.', '']
    # Fixed section selection and source order; no application-specific keyword scoring.
    summary = ([('application_overview', 0, assessment['application_overview'][0])]
               if assessment['application_overview'] else [])
    summary += [('security_relevant_observations', i, f)
                for i, f in enumerate(assessment['security_relevant_observations'])]
    for s, i, f in summary[:4]:
        lines.append(f'- {safe(f["claim"])} [{LABELS[f["classification"]]}] '
                     f'([details](#finding-{s.replace("_", "-")}-{i}))')
    if not summary:
        lines.append('No overview or security observations were supplied. This does not establish absence of risk.')
    lines += ['', '## Potential impact and practical recommendations', '',
              'The following are general analyst follow-up guidance, not additional subject findings or severity ratings:', '',
              '- Review the security and operational observations below for effects on disclosure, '
              'operational decisions, and trust boundaries. Business impact and exploitability are not established by this rendering.',
              '- Confirm intended public exposure and access boundaries with the application owner; '
              'test authorization only within a separately approved scope.',
              '- Corroborate reported inconsistencies, timestamps, and control assertions with authoritative records '
              'before relying on them or declaring a vulnerability.',
              '- Resolve unknowns and validate cited evidence before prioritizing remediation.', '']
    for heading, sections in GROUPS:
        lines += [f'## {heading}', '']
        if not any(assessment[s] for s in sections):
            lines += ['No items supplied; no conclusion follows from this omission.', '']
        for section in sections:
            for index, f in enumerate(assessment[section]):
                anchor = f'finding-{section.replace("_", "-")}-{index}'
                lines += [f'<a id="{anchor}"></a>',
                          f'### {safe(f["entity"])} — {safe(f["attribute"])}', '',
                          f'**{LABELS[f["classification"]]}** · Source `{section}:{index}`', '',
                          safe(f['claim']), '',
                          '**Structured value:** ' + ('Unknown (`null`)' if f['value'] is None else
                              safe(json.dumps(f['value'], ensure_ascii=False))), '',
                          '**Supporting evidence:** ' + (', '.join(
                              f'[{safe(e)}](#evidence-{ids.index(e)})' for e in f['evidence_ids'])
                              or 'None cited; support is not established.'), '']
    lines += ['## Evidence index and provenance', '',
              'Evidence links open the original observation file. HTTP status identifies the recorded response, '
              'not the truth of its content. Claims, classifications, entities, attributes, values, and citations '
              'are preserved above; confidence values remain in the original assessment. '
              'No semantic validation or factual correction is performed.', '',
              f'- [Original structured assessment]({assessment_link})',
              f'- [Original HTTP observations]({evidence_link})', '']
    for i, o in enumerate(observations):
        lines += [f'<a id="evidence-{i}"></a>',
                  f'- **{safe(o["id"])}** — {safe(o["resource"])}; HTTP {safe(o["status"])} '
                  f'([original response]({evidence_link}))']
    return '\n'.join(lines) + '\n'


def generate(run, output, title):
    run, output = Path(run).resolve(), Path(output).resolve()
    assessment_path, evidence_path = run / 'report/assessment.json', run / 'observations.json'
    # Outputs must be separate from immutable source run directories.
    if output == run or run in output.parents:
        raise ValueError('Output must be outside the original run directory')
    assessment = json.loads(assessment_path.read_text())
    observations = json.loads(evidence_path.read_text())
    from urllib.parse import quote
    link = lambda p: quote(os.path.relpath(p, output), safe='/')
    body = render(assessment, observations, assessment_link=link(assessment_path),
                  evidence_link=link(evidence_path), title=title)
    provenance = {'format': 'preliminary-recon-v1', 'source_run': str(run),
                  'assessment_sha256': digest(assessment_path), 'observations_sha256': digest(evidence_path),
                  'renderer_sha256': digest(Path(__file__)),
                  'report_sha256': hashlib.sha256(body.encode()).hexdigest(),
                  'transformation': 'Deterministic presentation; no inference, correction, or severity assignment'}
    output.mkdir(parents=True, exist_ok=False)
    (output / 'report.md').write_text(body, encoding='utf-8')
    (output / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path, help='New directory outside source run')
    parser.add_argument('--title', default='Preliminary security reconnaissance assessment')
    args = parser.parse_args()
    generate(args.run, args.output, args.title)


if __name__ == '__main__':
    main()
