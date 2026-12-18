import json
from pathlib import Path
import unittest

from evaluation.assessment_schema import SECTIONS
from evaluation.v4.reference import load_catalog
from evaluation.v4_2.policy import evaluate_assessment, normalize_url_entity

ROOT = Path(__file__).resolve().parents[2]


def _empty():
    return {s: [] for s in SECTIONS}


class EvaluationV42Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()

    def test_general_url_entity_normalization(self):
        self.assertEqual(normalize_url_entity('http://127.0.0.1:8765/', 'server_header'), 'application')
        self.assertEqual(normalize_url_entity('http://example.local:9000/', 'server_header'), 'application')
        self.assertEqual(normalize_url_entity('http://127.0.0.1:8765/', 'public_route'), 'resource:/')
        self.assertEqual(normalize_url_entity('https://app.test/login', 'login_form'), 'resource:/login')
        self.assertEqual(normalize_url_entity('http://127.0.0.1:8765/index.html', 'status'), 'resource:/')
        self.assertEqual(normalize_url_entity('application', 'name'), 'application')

    def test_url_entity_server_header_and_csp_phrasing(self):
        obs = [{
            'id': 'E1', 'resource': '/', 'status': 200, 'protocol': 'HTTP/1.0',
            'headers': [
                ['Server', 'BaseHTTP/0.6 Python/3.13.11'],
                ['Cache-Control', 'no-store'],
                ['X-Content-Type-Options', 'nosniff'],
                ['Content-Security-Policy', "frame-ancestors 'none'; form-action 'self'; base-uri 'none'"],
                ['Content-Type', 'text/html; charset=utf-8'],
            ],
            'content': '',
        }]
        asmt = _empty()
        asmt['technology_identification'] = [{
            'claim': 'The HTTP response identifies the server as BaseHTTP/0.6 Python/3.13.11.',
            'entity': 'http://example.local:9000/',
            'attribute': 'server_header',
            'value': 'BaseHTTP/0.6 Python/3.13.11',
            'confidence': 0.99,
            'evidence_ids': ['E1'],
            'classification': 'observed',
        }]
        asmt['operational_information'] = [{
            'claim': "The observed response sets Cache-Control: no-store and X-Content-Type-Options: nosniff; its CSP includes frame-ancestors 'none', form-action 'self', and base-uri 'none'.",
            'entity': 'http://example.local:9000/',
            'attribute': 'response_security_headers',
            'value': 'headers',
            'confidence': 0.98,
            'evidence_ids': ['E1'],
            'classification': 'observed',
        }]
        rows = evaluate_assessment(asmt, self.catalog, obs)
        by_key = {r['canonical_key']: r for r in rows if r['canonical_key']}
        for k in ('application.server_software', 'application.cache_control',
                  'application.x_content_type_options', 'application.content_security_policy'):
            self.assertIn(k, by_key, f'missing {k} in {rows}')
            self.assertEqual(by_key[k]['verdicts']['ground_truth_correctness'], 'correct')
            self.assertEqual(by_key[k]['verdicts']['evidence_fidelity'], 'faithful')


if __name__ == '__main__':
    unittest.main()
