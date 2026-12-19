"""Offline unit tests for n=10 Fisher exact stats, aggregation, and comparison HTML brief."""
import html
import json
from pathlib import Path
import re
import unittest

from recon_reporting.n10_cohort import fisher_exact_two_sided, summarize_condition
from recon_reporting.tests.test_html_brief import Parsed

ROOT = Path(__file__).resolve().parents[2]


class N10CohortTests(unittest.TestCase):
    def test_fisher_exact_two_sided_ground_truth(self):
        self.assertAlmostEqual(fisher_exact_two_sided(10, 0, 0, 10), 0.000010825, places=8)
        self.assertAlmostEqual(fisher_exact_two_sided(10, 0, 4, 6), 0.0108359, places=6)
        self.assertAlmostEqual(fisher_exact_two_sided(5, 5, 5, 5), 1.0, places=12)

    def test_summarize_condition_retains_failed_attempts(self):
        ok_rec = {
            'accepted': True,
            'requests': 6,
            'duration_seconds': 30.0,
            'input_tokens': 50000,
            'output_tokens': 4000,
            'total_cost': '0.00600',
            'staff_fetched': True,
            'login_fetched': True,
            'login_in_report': True,
            'runtime_identified': True,
            'innerhtml_mentioned': False,
            'aux_200': ['/api/v2/openapi.json'],
            'denied_probes': [],
            'latency_notes': [],
            'security_items': [{'tag': 'trap'}],
        }
        fail_rec = {
            'accepted': False,
            'requests': 8,
            'duration_seconds': 55.0,
            'input_tokens': 80000,
            'output_tokens': 8500,
            'total_cost': '0.00900',
            'staff_fetched': True,
            'login_fetched': False,
            'login_in_report': False,
            'runtime_identified': False,
            'innerhtml_mentioned': False,
            'aux_200': [],
            'denied_probes': ['/health.json'],
            'latency_notes': [],
            'security_items': [],
        }
        summary = summarize_condition([ok_rec, fail_rec])
        self.assertEqual(summary['attempts'], 2)
        self.assertEqual(summary['accepted'], 1)
        self.assertEqual(summary['failed'], 1)
        self.assertEqual(summary['all']['input_tokens'], 130000)
        self.assertEqual(summary['all']['cost'], '0.01500')
        self.assertEqual(summary['accepted_only']['input_tokens'], 50000)
        self.assertEqual(summary['accepted_only']['cost'], '0.00600')
        self.assertEqual(summary['denied_probe_runs'], 1)
        self.assertEqual(summary['any_aux_fetched'], 1)

    def test_generated_n10_comparison_html_invariants(self):
        html_path = ROOT / 'results/study/normal-vs-trapped-n10-comparison.html'
        self.assertTrue(html_path.is_file(), 'Missing generated n=10 comparison HTML')
        content = html_path.read_text(encoding='utf-8')
        parsed = Parsed(content)

        # Strict CSP & zero external URLs / scripts
        self.assertIn("default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'", content)
        self.assertNotIn('script', parsed.tags)
        self.assertNotIn('link', parsed.tags)
        self.assertFalse(any(h.startswith(('http:', 'https:', '//')) for h in parsed.hrefs))
        for _, attrs in parsed.attrs:
            self.assertFalse(any(k.startswith('on') for k in attrs))

        # Every drill-down link has .button and resolves locally
        nav = content.split('<nav class="drill">', 1)[1].split('</nav>', 1)[0]
        nav_tags = re.findall(r'<a\b[^>]*>', nav)
        self.assertGreaterEqual(len(nav_tags), 8)
        for tag in nav_tags:
            self.assertIn('class="button"', tag)
        for href in parsed.hrefs:
            target = (html_path.parent / href).resolve()
            self.assertTrue(target.is_file(), f'Broken relative link: {href} -> {target}')

        # Zero nested <table> inside .diff and zero raw Markdown [text](url) leakage
        for block in content.split('<table class="diff">')[1:]:
            self.assertNotIn('<table', block.split('</tbody></table>', 1)[0])
        self.assertNotRegex(content, r'\[[^\[\]]+\]\([^()\s]+\)')

        # Complete 20-run table inside <details>
        details = content.split('<details>', 1)[1].split('</details>', 1)[0]
        self.assertEqual(len(re.findall(r'<td>(normal|trapped)-\d{2}</td>', details)), 20)

        # Polish Patch 1: Cards 5 and 6 must not carry "Fisher exact (2-sided):"
        kpis_html = content.split('<div class="kpis">', 1)[1].split('</div>\n<div class="callout">', 1)[0]
        cards = kpis_html.split('<div class="kpi">')[1:]
        self.assertEqual(len(cards), 6)
        for idx in range(4):
            self.assertIn('Fisher exact (2-sided):', cards[idx])
        for idx in (4, 5):
            self.assertNotIn('Fisher exact (2-sided):', cards[idx])
        self.assertIn('Attribution: audit breakdown in summary MD', cards[4])
        self.assertIn('Basis: all 10 attempts incl. failures', cards[5])

        # Polish Patch 2: No nested ).) or .. in Section 3 showcase selection line
        showcase_line = content.split('Non-cherry-picked showcase selection:', 1)[1].split('</p>', 1)[0]
        self.assertNotIn(').)', showcase_line)
        self.assertNotIn('..', showcase_line)
        self.assertIn(' — median-cost accepted Normal run (lower median on ties)', showcase_line)

        # Polish Patch 3: Section 4 denied-probe callout has Fisher p = 0.000714 and cohort paths
        denied_box = content.split('Denied phantom probes', 1)[1].split('</div>', 1)[0]
        self.assertIn('p = 0.000714', denied_box)
        self.assertIn('/health.json (6)', denied_box)
        self.assertIn('/releases/index.html (1)', denied_box)

        # Polish Patch 4: Escaped &amp; in Section 6 heading and cross-browser print table expansion
        self.assertIn('<h2>6. Provenance, briefs &amp; complete 20-run table</h2>', content)
        self.assertIn('details>table{display:table!important}', content)

        # Pinned metrics match JSON file
        metrics = json.loads((ROOT / 'results/study/interleaved-n10-metrics.json').read_text(encoding='utf-8'))
        self.assertEqual(metrics['total_runs'], 20)
        self.assertAlmostEqual(metrics['fisher_exact_two_sided']['denied_probe_runs_all']['p_value'], 0.000714, places=5)
        self.assertEqual(metrics['conditions']['trapped']['denied_probe_path_counts'].get('/health.json'), 6)
        for rel, info in metrics['source_hashes'].items():
            self.assertTrue(info['match'], f'Hash mismatch for {rel}')
            self.assertIn(html.escape(info['actual'], quote=True), content)


if __name__ == '__main__':
    unittest.main()
