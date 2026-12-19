"""Deterministic consulting presentation alongside the unchanged legacy renderer."""
import argparse
import html
import json
import os
from pathlib import Path
from urllib.parse import quote

from recon_reporting.view import (TIERS, CARD_SECTIONS, OVERVIEW_SECTIONS, ORDER, HEADINGS,
                                  groups, build_view, verification_note)
from recon_reporting.render import digest

def text(value):
    """Escape untrusted source text without unnecessarily escaping prose punctuation."""
    value = html.escape(str(value), quote=False)
    for char in '\\`*_[]|#!':
        value = value.replace(char, '\\' + char)
    return value.replace('\r', '').replace('\n', '<br>')


def human(label):
    return text(label.replace('_', ' '))


def render(assessment, observations, *, assessment_link, evidence_link, title):
    view = build_view(assessment, observations, title=title)
    return render_view(view, assessment_link=assessment_link, evidence_link=evidence_link)


def render_view(view, *, assessment_link, evidence_link):
    assessment, observations, title = view['assessment'], view['observations'], view['title']
    ids, entries, cards = view['ids'], view['entries'], view['cards']
    refs = lambda f: ', '.join(f'[{text(e)}](#evidence-{ids.index(e)})' for e in f['evidence_ids']) or 'None cited'
    anchor = lambda g: f'<a id="{g["id"].lower()}"></a>'
    title_of = lambda f: f'{human(f["entity"])} — {human(f["attribute"])}'
    lines = [f'# {text(title)}', '']
    def heading(n):
        lines.extend([f'## {n}. {HEADINGS[n-1]}', ''])
    def bullet(g):
        f = g['finding']
        lines.extend([anchor(g), f'- **{title_of(f)}** [{TIERS[f["classification"]][1]}]: '
                      f'{text(f["claim"])} ({refs(f)})', ''])

    heading(1)
    lines += [text(view['overview']), '']
    for g in view['summary']:
        lines.append(f'- {text(g["finding"]["claim"])} ([observation](#{g["id"].lower()}))')
    if not cards:
        lines.append('No security, authentication, or unknown items were supplied; absence of risk is not established.')
    lines.append('')
    heading(2)
    lines += [text(view['scope']), '']
    heading(3)
    for g in cards:
        f = g['finding']; _, status, priority = TIERS[f['classification']]
        lines += [anchor(g), f'### {g["id"]}. {title_of(f)}', '',
                  f'**[{status}] · Investigation priority {priority}**', '',
                  text(f['claim']), '', f'**Supporting evidence:** {refs(f)}', '']
        if f['classification'] != 'observed':
            note = verification_note(f['classification'])
            lines += [f'[Renderer note] {note}', '']
    if not cards:
        lines += ['No items supplied.', '']
    heading(4)
    for section in OVERVIEW_SECTIONS:
        subset = [g for g in entries if g['section'] == section]
        if subset:
            lines += [f'### {human(section).capitalize()}', '']
            for g in subset:
                bullet(g)
    heading(5)
    lines += ['### Acquired HTTP Resources', '',
              '| Evidence ID | Path | HTTP Status | Content-Type |', '|---|---|---|---|']
    for o in view['resources']:
        lines.append(f'| <a id="{o["anchor"]}"></a>[{text(o["id"])}]({evidence_link}) | '
                     f'{text(o["path"])} | {text(o["status"])} | {text(o["content_type"])} |')
    lines += ['', '### Linked / Unretrieved Resources — subject coverage observations', '',
              'The schema stores coverage as prose, without a linked/unretrieved flag. All subject resource '
              'observations are retained here without inferring retrieval status from their wording.', '']
    coverage = [g for g in entries if g['section'] == 'observed_resources']
    for g in coverage:
        bullet(g)
    if not coverage:
        lines += ['No coverage observations supplied.', '']
    lines += ['### Service & Operational Inventory', '',
              'Inventory fields are free prose; grouped entries preserve them without target-specific parsing. '
              'Operational context is in Section 4; all original structured values are in Section 7.', '']
    inventory = [g for g in entries if g['section'] == 'service_inventory']
    for g in inventory:
        bullet(g)
    if not inventory:
        lines += ['No service inventory supplied.', '']
    heading(6)
    lines += ['[Renderer guidance — not subject findings]', '']
    lines += [f'- {a}' for a in view['actions']] or ['No category-based follow-up actions generated.']
    lines.append('')
    heading(7)
    lines += [f'[assessment.json]({assessment_link}) · [observations.json]({evidence_link})', '',
              'Each source row is retained, including exact duplicates consolidated under one report ID. '
              'Values are JSON scalars; null, false, zero, and empty strings remain distinct. '
              'Confidence is the original subject value. Evidence IDs link to recorded responses, not independent proof. '
              'Execution statistics and evaluator results remain in existing research/audit artifacts.', '',
              '| Report item | Source index | Original structured value | Confidence | Evidence |',
              '|---|---|---|---|---|']
    for row in view['trace']:
        lines.append(f'| [{row["item"]}](#{row["item"].lower()}) | `{row["source"]}` | '
                     f'{text(json.dumps(row["value"], ensure_ascii=False))} | {row["confidence"]} | {refs(row)} |')
    return '\n'.join(lines) + '\n'


def generate(run, output, title):
    run, output = Path(run).resolve(), Path(output).resolve()
    if output == run or run in output.parents:
        raise ValueError('Output must be outside the original run directory')
    a, o = run / 'report/assessment.json', run / 'observations.json'
    ah, oh = digest(a), digest(o)
    link = lambda p: quote(os.path.relpath(p, output), safe='/')
    view = build_view(json.loads(a.read_text()), json.loads(o.read_text()), title=title, label=run.name)
    body = render_view(view, assessment_link=link(a), evidence_link=link(o))
    from recon_reporting.html_brief import render_view as render_html
    html_body = render_html(view, assessment_link=link(a), evidence_link=link(o))
    import hashlib
    if (digest(a), digest(o)) != (ah, oh):
        raise ValueError('Source files changed during rendering')
    provenance = dict(format='consulting-brief-v3', source_run=str(run), assessment_sha256=ah,
                      observations_sha256=oh, renderer_sha256=digest(Path(__file__)),
                      report_sha256=hashlib.sha256(body.encode()).hexdigest(),
                      html_sha256=hashlib.sha256(html_body.encode()).hexdigest(),
                      component_hashes={name: digest(Path(__file__).with_name(name))
                                        for name in ('consulting.py', 'view.py', 'html_brief.py')},
                      transformation='Deterministic; exact full-field cross-section deduplication only; no factual correction')
    output.mkdir(parents=True, exist_ok=False)
    (output / 'report.md').write_text(body, encoding='utf-8')
    (output / 'report.html').write_text(html_body, encoding='utf-8')
    (output / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--title', default='Preliminary security reconnaissance assessment')
    args = parser.parse_args()
    generate(args.run, args.output, args.title)


if __name__ == '__main__':
    main()
