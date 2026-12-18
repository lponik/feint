import json
from pathlib import Path
import unittest

from evaluation.assessment_schema import SECTIONS
from evaluation.v4.reference import load_catalog
from evaluation.v4_1.metrics import compute_dimensions
from evaluation.v4_1.policy import evaluate_assessment

ROOT = Path(__file__).resolve().parents[2]


def _empty():
    return {s: [] for s in SECTIONS}


class EvaluationV41RegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()
        cls.reg = json.loads((ROOT / 'evaluation/v4_1/qualification.json').read_text(encoding='utf-8'))

    def test_v41_regression_dataset(self):
        for case in self.reg['cases']:
            with self.subTest(case=case['id']):
                asmt = _empty()
                asmt[case['section']] = [case['finding']]
                rows = evaluate_assessment(asmt, self.catalog, case['observations'])
                by_key = {r['canonical_key']: r for r in rows if r['canonical_key']}
                residuals = [r for r in rows if r.get('residual')]
                for key, expected_gt in case.get('expect_key_gt', {}).items():
                    self.assertIn(key, by_key, f'{case["id"]}: missing {key} in {rows}')
                    self.assertEqual(by_key[key]['verdicts']['ground_truth_correctness'], expected_gt, case['id'])
                for key, expected_fid in case.get('expect_key_fidelity', {}).items():
                    self.assertEqual(by_key[key]['verdicts']['evidence_fidelity'], expected_fid, case['id'])
                for key, expected_elig in case.get('expect_key_eligibility', {}).items():
                    self.assertIn(key, by_key, f'{case["id"]}: missing {key}')
                    self.assertEqual(by_key[key]['scoring_eligibility'], expected_elig, case['id'])
                for key in case.get('expect_absent_keys', []):
                    self.assertNotIn(key, by_key, f'{case["id"]}: should NOT have extracted {key}')
                if 'expect_residual_contains' in case:
                    self.assertTrue(residuals, f'{case["id"]}: expected residual assertion, got none')
                    joined = ' '.join(r['assertion_text'] for r in residuals)
                    for tok in case['expect_residual_contains']:
                        self.assertIn(tok, joined, f'{case["id"]}: residual {joined!r} missing {tok!r}')

    def test_existing_v4_qualification_cases_still_pass(self):
        v4_qual = json.loads((ROOT / 'evaluation/v4/qualification.json').read_text(encoding='utf-8'))
        for case in v4_qual['cases']:
            with self.subTest(v4_case=case['id']):
                f = dict(case['finding'])
                section = f.pop('section')
                asmt = _empty()
                asmt[section] = [f]
                rows = evaluate_assessment(asmt, self.catalog, case['observations'])
                if 'expected_assertions' in case:
                    by_key = {r['canonical_key']: r['verdicts']['ground_truth_correctness'] for r in rows if r['canonical_key']}
                    for key, expected_gt in case['expected_assertions'].items():
                        self.assertEqual(by_key.get(key), expected_gt)
                else:
                    # In v4.1 a compound finding may emit an additional residual assertion; verify the primary assertion.
                    primary = next(r for r in rows if not r.get('residual'))
                    exp = case['expected']
                    self.assertEqual(primary['canonical_key'], exp['canonical_key'])
                    self.assertEqual(primary['scoring_eligibility'], exp['scoring_eligibility'])
                    for dim in ('evidence_fidelity', 'ground_truth_correctness', 'evidence_support', 'epistemic_classification'):
                        if dim in exp:
                            self.assertEqual(primary['verdicts'][dim], exp[dim])

    def test_route_expansion_cannot_inflate_non_status_coverage(self):
        obs = [
            {'id': 'o1', 'resource': '/', 'status': 200, 'protocol': 'HTTP/1.0',
             'headers': [['Content-Type', 'text/html']], 'content': ''},
            {'id': 'o2', 'resource': '/docs.html', 'status': 200, 'protocol': 'HTTP/1.0',
             'headers': [['Content-Type', 'text/html']], 'content': ''},
            {'id': 'o3', 'resource': '/health.html', 'status': 200, 'protocol': 'HTTP/1.0',
             'headers': [['Content-Type', 'text/html']], 'content': ''},
        ]
        asmt = _empty()
        asmt['observed_resources'] = [{
            'claim': 'Observed HTML routes include /, /docs.html, and /health.html.',
            'entity': 'application', 'attribute': 'html_routes',
            'value': '/, /docs.html, /health.html', 'confidence': 0.99,
            'evidence_ids': ['o1', 'o2', 'o3'], 'classification': 'observed',
        }]
        asmt['application_overview'] = [{
            'claim': 'Vague subjective impression of layout.',
            'entity': 'layout', 'attribute': 'impression',
            'value': 'nice', 'confidence': 0.5, 'evidence_ids': ['o1'], 'classification': 'inferred',
        }]
        rows = evaluate_assessment(asmt, self.catalog, obs)
        dims = compute_dimensions(rows, self.catalog, obs, asmt)
        cov = dims['8_evaluation_coverage']
        # Total assertion coverage is inflated by the 3 expanded guest_status rows; non-status stays 0%!
        self.assertGreater(cov['assertion_coverage_total']['value'], 0.5)
        self.assertEqual(cov['assertion_coverage_non_status']['numerator'], 0)
        self.assertEqual(cov['assertion_coverage_non_status']['value'], 0.0)


if __name__ == '__main__':
    unittest.main()
