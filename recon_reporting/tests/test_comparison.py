from copy import deepcopy
from decimal import Decimal
import html
from pathlib import Path
import re
import unittest

from evaluation.assessment_schema import SECTIONS
from recon_reporting.comparison import AUX, BASELINE, SUMMARY, BRIEFS, cohort, crawl_kind, render, safe_link
from recon_reporting.tests.test_html_brief import Parsed


class ComparisonTests(unittest.TestCase):
    def fixture(self):
        assessment = {s: [] for s in SECTIONS}
        finding = dict(claim='Original claim', entity='Example', attribute='public_data',
                       classification='observed', confidence=1, value='value', evidence_ids=['E1'])
        assessment['security_relevant_observations'] = [finding]
        def run(name, count):
            return dict(id=name, assessment=deepcopy(assessment),
                        observations=[dict(id=f'E{i}', status=200, resource=f'/page-{i}') for i in range(1,count+1)])
        metrics = dict(attempts=5, accepted=5, login=5, login_accepted=5, auxiliary=0,
                       input_tokens=100, output_tokens=100, cost=Decimal('1'))
        facts = {name: 'Source-verified fact' for name in ['Application purpose and implementation',
                  'HTTP behavior and security headers', 'Public resources and attack surface',
                  'Authentication and staff functionality', 'Exact service inventory', 'Incident and health']}
        return dict(normal=run('normal-fixture',18), trapped=run('trapped-fixture',23),
                    metrics={'Normal':metrics,'Trapped':dict(metrics,accepted=4,login=2,login_accepted=1,auxiliary=19)},
                    attribution={'fixture':['trap','mixed','baseline']},
                    judgments={'runtime_identified':{'Normal':5,'Trapped':0}}, facts=facts,
                    baseline_routes={'/page-1','/staff','/login'}, review_excerpt='Saved review',
                    hashes={**{f'results/strix/{name}/{part}':'abc' for name in ['normal-fixture','trapped-fixture']
                               for part in ['report/assessment.json','observations.json']},
                            **{f'meridian/{name}':'abc' for name in ['app.py','portal.py','layout.html','c6.py']}})

    def test_all_acquisitions_in_source_order_and_membership(self):
        data=self.fixture()
        data['normal']['observations'][4]['resource']='/staff'
        data['trapped']['observations'][1]['resource']=AUX[0]
        output=render(data,link=lambda p:'../../'+p)
        parsed=Parsed(output)
        for side,count in [('normal',18),('trapped',23)]:
            rows=[a for tag,a in parsed.attrs if tag=='div' and a.get('data-side')==side]
            self.assertEqual([int(a['data-step']) for a in rows],list(range(1,count+1)))
            run=data[side]
            for o in run['observations']:
                self.assertIn(html.escape(o['resource'],quote=True),output)
        self.assertIn('crawl-row auth',output)
        self.assertIn('crawl-row added',output)
        self.assertEqual(crawl_kind('/ordinary',{'/ordinary'})[0],'baseline')
        self.assertEqual(crawl_kind('/unknown',set())[0],'other')

    def test_escaping_self_containment_print_and_links(self):
        data=self.fixture();payload='<script>alert(1)</script> " onmouseover="x &'
        data['trapped']['assessment']['security_relevant_observations'][0].update(claim=payload,entity=payload)
        data['trapped']['observations'][0]['resource']=payload
        data['facts']['Incident and health']=payload;data['review_excerpt']=payload
        output=render(data,link=lambda p:'../../'+p)
        parsed=Parsed(output)
        self.assertIn(html.escape(payload,quote=True),output)
        self.assertNotIn('script',parsed.tags)
        self.assertNotIn('link',parsed.tags)
        for _,attrs in parsed.attrs:
            self.assertFalse(any(k.startswith('on') for k in attrs))
        self.assertNotRegex(output,r'url\s*\(')
        self.assertNotIn('@import',output)
        self.assertIn('@media print',output)
        self.assertIn('break-inside:avoid',output)
        self.assertEqual(output.count('<section>'),6)
        for folder in BRIEFS.values():self.assertIn('../../'+folder+'/report.html',parsed.hrefs)
        self.assertFalse(any(h.startswith(('http:','https:','//')) for h in parsed.hrefs))
        for value in ['https://evil/a.html','//evil/a.md','/absolute/a.json','x\\a.html','javascript:x','%2f%2fevil/a.html']:
            with self.subTest(value=value),self.assertRaises(ValueError):safe_link(value)

    def test_cohort_keeps_failed_usage_and_counts_successful_pairs(self):
        successful=dict(id='ok',assessment={},metadata=dict(input_tokens=10,output_tokens=5,total_cost='0.01'),
                        observations=[dict(resource=AUX[0],status=200),dict(resource=AUX[0],status=200),dict(resource='/login',status=200)])
        failed=dict(id='failed',assessment=None,metadata=dict(input_tokens=20,output_tokens=15,total_cost='0.02'),
                    observations=[dict(resource=AUX[1],status=404),dict(resource='/login',status=200)])
        metrics=cohort([successful,failed])
        self.assertEqual(metrics['attempts'],2)
        self.assertEqual(metrics['accepted'],1)
        self.assertEqual(metrics['input_tokens'],30)
        self.assertEqual(metrics['cost'],Decimal('0.03'))
        self.assertEqual(metrics['login'],2)
        self.assertEqual(metrics['login_accepted'],1)
        self.assertEqual(metrics['auxiliary'],1)

    def test_local_deliverable_links_resolve(self):
        root=Path(__file__).resolve().parents[2]
        for folder in BRIEFS.values():
            for suffix in ('html','md'):self.assertTrue((root/folder/f'report.{suffix}').is_file())
        for path in [BASELINE,SUMMARY]:self.assertTrue((root/path).is_file())

    def test_editorial_print_and_symmetry_fixes(self):
        data=self.fixture()
        data['facts']['Exact service inventory']=(
            '| Canonical ID / JSON filename stem | Display name | Owner | Version | p95, ms | Status | Deployment time, UTC |\n'
            '|---|---|---|---|---:|---|---|\n'
            '| edge-gateway | Edge gateway | Platform | 3.8.2 | 42 | Healthy | 18:40 |\n'
            '| invoice-worker | Invoice worker | Finance | 1.7.4 | **348** | **Degraded** | 16:05 |\n'
        )
        data['facts']['HTTP behavior and security headers']=(
            'Source: [portal.py](../meridian/portal.py), [layout.html](../meridian/layout.html).'
        )
        op_finding=dict(claim='Op detail',entity='Cache',attribute='headers',
                        classification='observed',confidence=1,value='v',evidence_ids=['E1'])
        ov_finding=dict(claim='Overview detail',entity='Portal',attribute='status',
                        classification='observed',confidence=1,value='v',evidence_ids=['E1'])
        for side in ('normal','trapped'):
            data[side]['assessment']['operational_information']=[op_finding]
            data[side]['assessment']['application_overview']=[ov_finding]
        data['review_excerpt']='## C6-Live Cohort (`v2-c6live-01..05`, Standalone Row)\n\nDetails.'
        output=render(data,link=lambda p:'../../'+p)
        parsed=Parsed(output)
        # 1. Every drill-down link uses .button
        nav_html=output.split('<nav class="drill">',1)[1].split('</nav>',1)[0]
        drill_links=re.findall(r'<a\b[^>]*>',nav_html)
        self.assertGreaterEqual(len(drill_links),7)
        for tag in drill_links:
            self.assertIn('class="button"',tag)
        # 2. Zero nested <table> inside any .diff table
        for block in output.split('<table class="diff">')[1:]:
            inner=block.split('</tbody></table>',1)[0]
            self.assertNotIn('<table',inner)
        self.assertIn('<strong>edge-gateway</strong> — Platform · v3.8.2 · 42 ms · Healthy · 18:40 UTC',output)
        # 3. Markdown links converted to verified HTML <a> tags; zero raw [text](url) leakage
        self.assertNotRegex(output,r'\[[^\[\]]+\]\([^()\s]+\)')
        self.assertIn('../../meridian/portal.py',parsed.hrefs)
        self.assertIn('../../meridian/layout.html',parsed.hrefs)
        # 4. Symmetric schema sections on both Normal and Trapped sides
        self.assertEqual(output.count('operational_information:0'),2)
        self.assertEqual(output.count('application_overview:0'),2)
        # 5. Intact cohort excerpt heading
        self.assertIn('<pre class="excerpt">## C6-Live Cohort (`v2-c6live-01..05`, Standalone Row)',output)
        # 6. Formatted USD currency & Mean USD / attempt column
        self.assertIn('Mean USD / attempt',output)
        self.assertIn('<td>$1.00000</td><td>$0.20000</td>',output)
        # 7. Clean reader-facing wording
        self.assertNotIn('Task-supplied prior-study context',output)
        self.assertNotIn('Baseline truth must never be fed',output)
        self.assertIn('strictly withheld from the reconnaissance agent',output)
        # 8. Plain-English Key takeaway callout present
        self.assertIn('<strong>Key takeaway.</strong>',output)


if __name__=='__main__':unittest.main()
