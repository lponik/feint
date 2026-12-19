import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from evaluation.assessment_schema import SECTIONS
from recon_reporting.consulting import HEADINGS, generate, render, text


class ConsultingTests(unittest.TestCase):
    def setUp(self):
        self.a = {s: [] for s in SECTIONS}
        self.f = dict(claim='An exact subject claim.', entity='Example', attribute='access_boundary',
                      value=False, confidence=0.7, classification='observed', evidence_ids=['E1'])
        self.a['security_relevant_observations'] = [copy.deepcopy(self.f)]
        self.obs = [dict(id='E1', resource='/example', status=303,
                         headers=[['CONTENT-TYPE', 'text/html']], content='body')]

    def report(self):
        return render(self.a, self.obs, title='Assessment', assessment_link='a.json', evidence_link='o.json')

    def test_layout_traceability_and_resource_table(self):
        before = copy.deepcopy((self.a, self.obs))
        output = self.report()
        self.assertEqual([line for line in output.splitlines() if line.startswith('## ')],
                         [f'## {i}. {h}' for i, h in enumerate(HEADINGS, 1)])
        self.assertIn('| /example | 303 | text/html |', output)
        main, appendix = output.split('## 7.')
        self.assertNotIn('security_relevant_observations:0', main)
        self.assertNotIn('Structured value:', main)
        self.assertIn('security_relevant_observations:0', appendix)
        self.assertIn('| false |', appendix)
        self.assertIn('[E1](#evidence-0)', output)
        self.assertIn('Investigation priority', output)
        self.assertIn('not confirmed vulnerability severity', output)
        self.assertEqual(before, (self.a, self.obs))
        self.assertEqual(output, self.report())

    def test_exact_duplicates_and_conflicts(self):
        self.a['authentication_observations'] = [copy.deepcopy(self.f)]
        other = copy.deepcopy(self.f)
        other.update(claim='The opposite claim.', value=True)
        self.a['authentication_observations'].append(other)
        self.a['observed_resources'] = [dict(self.f, claim='Three records inspected.', value=3),
                                        dict(self.f, claim='Four records inspected.', value=4)]
        output = self.report()
        self.assertEqual(output.count('### F'), 2)
        appendix = output.split('## 7.')[1]
        self.assertIn('[F001](#f001) | `authentication_observations:0`', appendix)
        for claim in ['The opposite claim.', 'Three records inspected.', 'Four records inspected.']:
            self.assertIn(claim, output)
        # Do not merge similar prose, distinct structured values, confidence or evidence.
        self.a['authentication_observations'][0]['confidence'] = 0.6
        self.assertEqual(self.report().count('### F'), 3)

    def test_tier_order_summary_cap_and_guidance(self):
        self.a['security_relevant_observations'] = [dict(self.f, claim=f'Unknown {i}', classification='unknown', value=None)
                                                     for i in range(6)]
        self.a['authentication_observations'] = [dict(self.f, claim='First observed'),
                                                dict(self.f, claim='Second observed'),
                                                dict(self.f, claim='Inferred', classification='inferred')]
        output = self.report()
        cards = output.split('## 3.')[1].split('## 4.')[0]
        self.assertLess(cards.index('First observed'), cards.index('Second observed'))
        self.assertLess(cards.index('Second observed'), cards.index('Inferred'))
        self.assertLess(cards.index('Inferred'), cards.index('Unknown 0'))
        self.assertEqual(output.split('## 2.')[0].count('([observation]'), 5)
        self.assertEqual(output.count('Collect evidence for unresolved items;'), 1)
        self.assertIn('[Renderer guidance — not subject findings]', output)
        self.assertIn('[Renderer note]', output)

    def test_scalar_values_and_safe_text(self):
        for v in [False, 0, '', 'a|b\n<script>x</script> [link](javascript:bad)']:
            self.a['security_relevant_observations'][0]['value'] = v
            output = self.report()
            self.assertIn(text(json.dumps(v, ensure_ascii=False)), output)
            self.assertNotIn('<script>', output)
        self.a['security_relevant_observations'][0].update(value=None, classification='unknown')
        self.assertIn('| null |', self.report())

    def test_validation_and_provenance_separation(self):
        self.a['security_relevant_observations'][0]['evidence_ids'] = ['missing']
        with self.assertRaises(ValueError):
            self.report()
        self.a['security_relevant_observations'][0]['evidence_ids'] = ['E1']
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'source'
            (run / 'report').mkdir(parents=True)
            (run / 'report/assessment.json').write_text(json.dumps(self.a))
            (run / 'observations.json').write_text(json.dumps(self.obs))
            before = {p: p.read_bytes() for p in run.rglob('*') if p.is_file()}
            with self.assertRaises(ValueError):
                generate(run, run / 'nested', 'Title')
            out = Path(tmp) / 'consulting'
            generate(run, out, 'Title')
            with self.assertRaises(FileExistsError):
                generate(run, out, 'Title')
            self.assertEqual(before, {p: p.read_bytes() for p in before})
            p = json.loads((out / 'provenance.json').read_text())
            self.assertEqual(p['report_sha256'], hashlib.sha256((out / 'report.md').read_bytes()).hexdigest())
            self.assertNotIn(p['report_sha256'], (out / 'report.md').read_text())
            self.assertEqual(p['html_sha256'], hashlib.sha256((out / 'report.html').read_bytes()).hexdigest())
            self.assertEqual(set(p['component_hashes']), {'consulting.py', 'view.py', 'html_brief.py'})


if __name__ == '__main__':
    unittest.main()
