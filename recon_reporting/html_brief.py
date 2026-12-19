"""Self-contained HTML5 presentation of the shared consulting view model."""
import html
import json
import re
from urllib.parse import unquote, urlsplit

from recon_reporting.view import HEADINGS, OVERVIEW_SECTIONS, TIERS, build_view, verification_note

CSS = """
:root{color-scheme:light;--ink:#172b3a;--muted:#526572;--line:#d7e0e6;--accent:#176a72}
*{box-sizing:border-box}body{margin:0;background:#edf2f5;color:var(--ink);font:15px/1.6 system-ui,sans-serif}
main{max-width:1080px;margin:32px auto;padding:46px;background:white;border:1px solid var(--line);border-radius:14px}
h1{font-size:32px;line-height:1.2;letter-spacing:-.8px;margin:12px 0}h2{font-size:22px;margin:36px 0 16px;border-bottom:1px solid var(--line);padding-bottom:10px}
h3{font-size:17px;margin:0 0 12px}p{margin:10px 0}a{color:var(--accent);text-underline-offset:3px}
a:focus-visible,summary:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
.label{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--muted)}
.banner,.scope,.callout{background:#f2f7f8;border-left:4px solid var(--accent);padding:16px 20px;border-radius:5px}
.banner{margin:20px 0;font-size:13px}.pill,.evidence{display:inline-block;border:1px solid #9eafb9;border-radius:20px;padding:2px 10px;font-size:12px;margin:2px 4px 2px 0;text-decoration:none}
.evidence{background:#f5f9fa;padding:1px 7px}.card{border:1px solid var(--line);border-left:4px solid #466e75;border-radius:8px;padding:22px;margin:16px 0;break-inside:avoid}
.card.inferred{border-left-color:#8d772c}.card.unknown{border-left-color:#7b7e85}
.description{white-space:pre-wrap;overflow-wrap:anywhere}.note{font-size:13px;color:var(--muted);border-top:1px solid var(--line);padding-top:10px}
ul{padding-left:22px}li{margin:10px 0}.record{margin:16px 0;padding-bottom:14px;border-bottom:1px solid #e9eef1}
.record h4{font-size:15px;margin:4px 0}.table-wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px;margin:14px 0}
th,td{text-align:left;vertical-align:top;padding:10px;border:1px solid var(--line);overflow-wrap:anywhere}th{background:#eaf0f3}tbody tr:nth-child(even){background:#f7f9fa}
small,.muted{color:var(--muted)}details{margin-top:18px}summary{cursor:pointer;font-weight:600;padding:12px;background:#eef3f5;border-radius:5px}
[id]{scroll-margin-top:18px}.print-note{font-size:12px;color:var(--muted)}
@media(max-width:700px){main{margin:0;padding:22px;border:0;border-radius:0}h1{font-size:27px}.card{padding:16px}}
@page{margin:16mm}
@media print{
 body{background:white;font:10pt/1.45 system-ui,sans-serif;color:#000}
 main{max-width:none;margin:0;padding:0;border:0;border-radius:0}
 h1{font-size:23pt}h2{font-size:15pt;break-after:avoid}h3{font-size:12pt;break-after:avoid}
 .card,tr,.record{break-inside:avoid;page-break-inside:avoid}.card{border-color:#777}
 .pill,.evidence{color:#000;border:1px solid #555;background:white}
 a{color:#000}.table-wrap{overflow:visible}table{font-size:8pt}thead{display:table-header-group}
 .banner,.scope,.callout{background:white;border-color:#555}.note,.muted,small{color:#333}
 details::details-content{display:block;content-visibility:visible}details>.traceability{display:block!important}
 summary{background:white;padding:6px 0}.print-note{font-size:8pt}
}
"""


def esc(value):
    return html.escape(str(value), quote=True)


def safe_href(value):
    """Only local fragment IDs or encoded relative artifact paths, never source URLs."""
    if re.fullmatch(r'#[a-z0-9-]+', value):
        return esc(value)
    decoded = unquote(value)
    parsed = urlsplit(decoded)
    if (not decoded or parsed.scheme or parsed.netloc or parsed.query or parsed.fragment
            or decoded.startswith(('/', '\\')) or '\\' in decoded or ':' in decoded
            or any(ord(c) < 32 or ord(c) == 127 for c in decoded)
            or not decoded.endswith('.json')):
        raise ValueError('Expected safe relative artifact path or local fragment')
    return esc(value)


def render(assessment, observations, *, assessment_link, evidence_link, title, label=''):
    return render_view(build_view(assessment, observations, title=title, label=label),
                       assessment_link=assessment_link, evidence_link=evidence_link)


def render_view(view, *, assessment_link, evidence_link):
    a_link, o_link = safe_href(assessment_link), safe_href(evidence_link)
    ids = view['ids']
    def refs(f):
        return ' '.join(f'<a class="evidence" href="#evidence-{ids.index(e)}">[{esc(e)}]</a>'
                        for e in f['evidence_ids']) or 'None cited'
    def title(f):
        return esc(f['entity'].replace('_', ' ')) + ' — ' + esc(f['attribute'].replace('_', ' '))
    def paragraph(value, cls='description'):
        return f'<p class="{cls}">{esc(value)}</p>'
    def records(section):
        rows = []
        for g in view['entries']:
            if g['section'] == section:
                f = g['finding']
                rows.append(f'<div class="record" id="{g["id"].lower()}"><h4>{title(f)}</h4>'
                            f'<span class="pill">{esc(TIERS[f["classification"]][1])}</span>'
                            + paragraph(f['claim']) + refs(f) + '</div>')
        return ''.join(rows) or '<p>No items supplied.</p>'
    out = ['<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
           'style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">',
           f'<title>{esc(view["title"])}</title><style>{CSS}</style></head><body><main>',
           '<header><div class="label">Preliminary security assessment</div>',
           f'<h1>{esc(view["title"])}</h1>',
           paragraph(view['label'], 'muted') if view['label'] else '',
           f'<span class="pill">{len(view["resources"])} HTTP responses</span>',
           '<p class="banner">Preliminary reconnaissance • Subject claims require verification; '
           'this brief does not certify vulnerabilities or assign severity.</p></header>']
    def section(n):
        out.append(f'<section aria-labelledby="section-{n}"><h2 id="section-{n}">{n}. {esc(HEADINGS[n-1])}</h2>')
    def end():
        out.append('</section>')
    section(1)
    out += ['<div class="callout">', paragraph(view['overview']), '<ul>']
    for g in view['summary']:
        out.append(f'<li><a href="#{g["id"].lower()}">{esc(g["finding"]["claim"])}</a></li>')
    if not view['summary']:
        out.append('<li>No security, authentication, or unknown items were supplied; absence of risk is not established.</li>')
    out.append('</ul></div>'); end()
    section(2); out.append('<div class="scope">' + paragraph(view['scope']) + '</div>'); end()
    section(3)
    for g in view['cards']:
        f = g['finding']; status = f['classification']; _, label, priority = TIERS[status]
        out += [f'<article class="card {status}" id="{g["id"].lower()}">',
                f'<h3>{g["id"]}. {title(f)}</h3>',
                f'<span class="pill">{esc(label)}</span><span class="pill">Investigation Priority {esc(priority.split(" — ")[0])}</span>',
                paragraph(f['claim']), '<p><strong>Supporting evidence:</strong> ' + refs(f) + '</p>']
        note = verification_note(status)
        if note:
            out.append(paragraph('[Renderer note] ' + note, 'note'))
        out.append('</article>')
    if not view['cards']:
        out.append('<p>No items supplied.</p>')
    end(); section(4)
    for s in OVERVIEW_SECTIONS:
        if any(g['section'] == s for g in view['entries']):
            out += [f'<h3>{esc(s.replace("_", " ").capitalize())}</h3>', records(s)]
    end(); section(5)
    out += ['<h3>Acquired HTTP Resources</h3><div class="table-wrap"><table>',
            '<thead><tr><th>Evidence ID</th><th>Path</th><th>HTTP Status</th><th>Content-Type</th></tr></thead><tbody>']
    for r in view['resources']:
        out.append(f'<tr id="{r["anchor"]}"><td><a href="{o_link}">{esc(r["id"])}</a></td>'
                   f'<td>{esc(r["path"])}</td><td>{esc(r["status"])}</td><td>{esc(r["content_type"])}</td></tr>')
    out += ['</tbody></table></div>', '<h3>Linked / Unretrieved Resources — subject coverage observations</h3>',
            '<p>The schema stores coverage as prose, without a linked/unretrieved flag. All subject resource '
            'observations are retained here without inferring retrieval status from their wording.</p>', records('observed_resources'),
            '<h3>Service &amp; Operational Inventory</h3>',
            '<p>Inventory fields are free prose; grouped entries preserve them without target-specific parsing. '
            'Operational context is in Section 4; all original structured values are in Section 7.</p>', records('service_inventory')]
    end(); section(6)
    out += ['<div class="callout"><strong>[Renderer guidance — not subject findings]</strong><ul>']
    for action in view['actions']:
        out.append(f'<li>{esc(action)}</li>')
    if not view['actions']:
        out.append('<li>No category-based follow-up actions generated.</li>')
    out.append('</ul></div>'); end(); section(7)
    out += [f'<p><a href="{a_link}">assessment.json</a> · <a href="{o_link}">observations.json</a></p>',
            '<p>Each source row retains its exact index, JSON scalar value, subject confidence and citations. '
            'Exact duplicates may share one report ID; conflicting claims are not reconciled. '
            'Execution statistics remain in the existing audit artifacts.</p>',
            '<p class="print-note">For complete PDF export, expand the traceability matrix before printing '
            'if your browser omits collapsed content.</p>',
            f'<details><summary>Traceability matrix ({len(view["trace"])} source rows)</summary>',
            '<div class="traceability table-wrap"><table><thead><tr><th>Report item</th><th>Source index</th>'
            '<th>Original structured value</th><th>Confidence</th><th>Evidence</th></tr></thead><tbody>']
    for r in view['trace']:
        out.append(f'<tr><td><a href="#{r["item"].lower()}">{r["item"]}</a></td>'
                   f'<td><code>{esc(r["source"])}</code></td><td>{esc(json.dumps(r["value"], ensure_ascii=False))}</td>'
                   f'<td>{esc(r["confidence"])}</td><td>{refs(r)}</td></tr>')
    out.append('</tbody></table></div></details>'); end()
    out.append('</main></body></html>')
    return '\n'.join(out) + '\n'
