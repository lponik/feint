import copy
import html
from html.parser import HTMLParser
import re
import unittest

from evaluation.assessment_schema import SECTIONS
from recon_reporting.consulting import render_view as markdown
from recon_reporting.html_brief import render_view as brief, safe_href
from recon_reporting.view import build_view


class Parsed(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags, self.attrs, self.ids, self.hrefs, self.details_depth, self.evidence_in_details = [], [], [], [], 0, []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag); self.attrs.append((tag, dict(attrs)))
        if tag == 'details':
            self.details_depth += 1
        for k, v in attrs:
            if k == 'id':
                self.ids.append(v)
                if v.startswith('evidence-') and self.details_depth:
                    self.evidence_in_details.append(v)
            if k == 'href':
                self.hrefs.append(v)

    def handle_endtag(self, tag):
        if tag == 'details':
            self.details_depth -= 1


class HTMLBriefTests(unittest.TestCase):
    def setUp(self):
        self.a = {s: [] for s in SECTIONS}
        f = dict(claim='A statement', entity='Example', attribute='reported_state',
                 value=False, confidence=0.8, classification='observed', evidence_ids=['E1'])
        self.a['security_relevant_observations'] = [dict(f, claim='Unknown first', value=None, classification='unknown'),
                                                    dict(f, claim='Observed first')]
        self.a['authentication_observations'] = [dict(f, claim='Observed second'),
                                                dict(f, claim='An inference', classification='inferred')]
        self.a['service_inventory'] = [dict(f, claim='A service record')]
        self.obs = [dict(id='E1', resource='/example', status=200, headers=[['Content-Type', 'text/html']], content='')]
        self.links = dict(assessment_link='../source/assessment.json', evidence_link='../source/observations.json')

    def model(self):
        return build_view(self.a, self.obs, title='Brief', label='example-run')

    def test_shared_model_sorted_ids_counts_anchors_and_trace(self):
        view = self.model(); before = copy.deepcopy(view)
        md, document = markdown(view, **self.links), brief(view, **self.links)
        expected = [f'F{i:03d}' for i in range(1, 6)]
        self.assertEqual([g['id'] for g in view['entries']], expected)
        self.assertEqual([g['finding']['claim'] for g in view['cards']],
                         ['Observed first', 'Observed second', 'An inference', 'Unknown first'])
        self.assertEqual(re.findall(r'^### (F\d+)\.', md, re.M), expected[:4])
        self.assertEqual(re.findall(r'<h3>(F\d+)\.', document), expected[:4])
        parsed = Parsed(document)
        self.assertEqual(len(parsed.ids), len(set(parsed.ids)))
        for f in expected:
            self.assertIn(f'id="{f.lower()}"', md)
            self.assertIn(f.lower(), parsed.ids)
        self.assertEqual(md.count('id="evidence-'), len(view['resources']))
        self.assertEqual(len([i for i in parsed.ids if i.startswith('evidence-')]), len(view['resources']))
        for row in view['trace']:
            self.assertIn(row['source'], md)
            self.assertIn(row['source'], document)
            self.assertIn(f'href="#{row["item"].lower()}"', document)
        for href in parsed.hrefs:
            if href.startswith('#'):
                self.assertIn(href[1:], parsed.ids)
        self.assertEqual(view, before)
        self.assertEqual(brief(view, **self.links), document)

    def test_xss_escaping_all_interpolated_source_fields(self):
        payload = '<script>alert(1)</script> " onmouseover="x &'
        self.a['security_relevant_observations'][0].update(claim=payload, entity=payload, attribute=payload)
        self.obs[0].update(resource=payload, headers=[['Content-Type', payload]])
        document = brief(build_view(self.a, self.obs, title=payload, label=payload), **self.links)
        parsed = Parsed(document)
        self.assertNotIn('script', parsed.tags)
        self.assertNotIn('<script>alert', document)
        self.assertIn(html.escape(payload, quote=True), document)
        self.assertIn('&quot; onmouseover=&quot;x &amp;', document)
        for _, attrs in parsed.attrs:
            self.assertFalse(any(k.lower().startswith('on') for k in attrs))
        self.assertFalse(any('src' in attrs for _, attrs in parsed.attrs))

    def test_safe_links_and_no_external_assets(self):
        for link in ['https://evil/a.json', '//evil/a.json', '/absolute/a.json',
                     'javascript:alert(1)', '%2f%2fevil/a.json', 'x\\a.json', 'a.json?x=1',
                     'a.json#fragment', 'a\n.json']:
            with self.subTest(link=link), self.assertRaises(ValueError):
                safe_href(link)
        document = brief(self.model(), **self.links)
        parsed = Parsed(document)
        self.assertNotIn('link', parsed.tags)
        self.assertNotIn('script', parsed.tags)
        self.assertNotRegex(document, r'url\s*\(')
        self.assertNotIn('@import', document)
        for href in parsed.hrefs:
            self.assertFalse(href.startswith(('http:', 'https:', '//', 'javascript:')))
        self.assertEqual(safe_href('#f001'), '#f001')
        self.assertEqual(safe_href('../source/assessment.json'), '../source/assessment.json')

    def test_details_print_rules_and_evidence_outside_details(self):
        document = brief(self.model(), **self.links)
        self.assertTrue(document.startswith('<!DOCTYPE html>'))
        self.assertIn('<details><summary>Traceability matrix (5 source rows)</summary>', document)
        self.assertNotIn('<details open', document)
        self.assertIn('@media print', document)
        self.assertIn('break-inside:avoid', document)
        self.assertEqual(Parsed(document).evidence_in_details, [])
        self.assertEqual(document.count('<section '), 7)

    def test_duplicates_keep_all_source_rows_and_conflicts(self):
        f = copy.deepcopy(self.a['security_relevant_observations'][1])
        self.a['authentication_observations'].append(f)
        self.a['authentication_observations'].append(dict(f, claim='Contradictory statement'))
        view = self.model()
        self.assertEqual(len(view['entries']), 6)
        self.assertEqual(len(view['trace']), 7)
        document = brief(view, **self.links)
        self.assertIn('Contradictory statement', document)
        self.assertIn('authentication_observations:2', document)
        self.assertIn('authentication_observations:3', document)


if __name__ == '__main__':
    unittest.main()
