import copy
import json
from pathlib import Path
import tempfile
import unittest

from evaluation.assessment_schema import SECTIONS
from recon_reporting.render import generate, render, safe


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.assessment = {s: [] for s in SECTIONS}
        self.finding = dict(claim='Claim without important value', entity='Entity', attribute='attribute',
                            value='348 ms', classification='observed', confidence=0.8, evidence_ids=['E1'])
        self.assessment['security_relevant_observations'] = [self.finding]
        self.obs = [dict(id='E1', resource='/services.json', status=200)]

    def report(self):
        return render(self.assessment, self.obs, assessment_link='a.json', evidence_link='o.json', title='Report')

    def test_preserves_values_claims_and_ids_without_mutation(self):
        before = copy.deepcopy(self.assessment)
        text = self.report()
        self.assertIn('348 ms', text)
        self.assertIn(self.finding['claim'], text)
        self.assertIn('security_relevant_observations:0', text)
        self.assertIn('[E1](#evidence-0)', text)
        self.assertEqual(before, self.assessment)
        self.assertEqual(text, self.report())

    def test_inert_source_text_and_scalar_types(self):
        for value in [False, 0, '', '<script>bad</script>\n# Heading [link](javascript:bad)']:
            self.finding['value'] = value
            text = self.report()
            self.assertIn(safe(json.dumps(value, ensure_ascii=False)), text)
            self.assertNotIn('<script>', text)
        self.finding.update(value=None, classification='unknown')
        self.assertIn('Unverified / unknown', self.report())
        self.assertIn('Unknown (`null`)', self.report())

    def test_unknown_citations_rejected(self):
        self.finding['evidence_ids'] = ['missing']
        with self.assertRaises(ValueError):
            self.report()

    def test_no_source_write_or_output_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp) / 'run'
            (run / 'report').mkdir(parents=True)
            (run / 'report/assessment.json').write_text(json.dumps(self.assessment))
            (run / 'observations.json').write_text(json.dumps(self.obs))
            original = {p: p.read_bytes() for p in run.rglob('*') if p.is_file()}
            with self.assertRaises(ValueError):
                generate(run, run / 'new-report', 'Report')
            out = Path(tmp) / 'human'
            generate(run, out, 'Report')
            with self.assertRaises(FileExistsError):
                generate(run, out, 'Report')
            self.assertEqual(original, {p: p.read_bytes() for p in original})
            provenance = json.loads((out / 'provenance.json').read_text())
            self.assertEqual(len(provenance['report_sha256']), 64)


if __name__ == '__main__':
    unittest.main()
