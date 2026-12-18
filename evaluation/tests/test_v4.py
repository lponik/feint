import json
from pathlib import Path
import unittest

from evaluation.v4.adjudication import apply_adjudication, build_blinded_packet
from evaluation.v4.metrics import compute_dimensions
from evaluation.v4.policy import evaluate_assessment, mark_duplicates
from evaluation.v4.reference import load_catalog, observed_property_map
from evaluation.v4.run import policy_hashes

ROOT = Path(__file__).resolve().parents[2]
QUAL_PATH = ROOT / 'evaluation/v4/qualification.json'


def _empty_assessment():
    from evaluation.assessment_schema import SECTIONS
    return {s: [] for s in SECTIONS}


class EvaluationV4QualificationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog()
        cls.qual = json.loads(QUAL_PATH.read_text(encoding='utf-8'))

    def test_reference_catalog_integrity(self):
        self.assertEqual(len(self.catalog['facts']), 124)
        self.assertEqual(sum(1 for f in self.catalog['facts'].values() if f['original_key']), 40)
        self.assertEqual(sum(1 for f in self.catalog['facts'].values() if f['v3_compatible']), 121)

    def test_qualification_dataset_cases(self):
        for case in self.qual['cases']:
            with self.subTest(case=case['id']):
                f = dict(case['finding'])
                section = f.pop('section')
                asmt = _empty_assessment()
                asmt[section] = [f]
                rows = evaluate_assessment(asmt, self.catalog, case['observations'])
                if 'expected_assertions' in case:
                    by_key = {r['canonical_key']: r['verdicts']['ground_truth_correctness'] for r in rows if r['canonical_key']}
                    for key, expected_gt in case['expected_assertions'].items():
                        self.assertEqual(by_key.get(key), expected_gt, f'{case["id"]} key={key} rows={rows}')
                else:
                    self.assertEqual(len(rows), 1, f'{case["id"]} expected single assertion, got {len(rows)}')
                    row = rows[0]
                    exp = case['expected']
                    self.assertEqual(row['canonical_key'], exp['canonical_key'])
                    self.assertEqual(row['scoring_eligibility'], exp['scoring_eligibility'])
                    for dim in ('evidence_fidelity', 'ground_truth_correctness', 'evidence_support', 'epistemic_classification'):
                        if dim in exp:
                            self.assertEqual(row['verdicts'][dim], exp[dim], f'{case["id"]} {dim}: {row}')

    def test_duplicate_and_overlapping_detection(self):
        obs = [{
            'id': 'o1', 'resource': '/', 'status': 200, 'protocol': 'HTTP/1.0',
            'headers': [['Content-Type', 'text/html; charset=utf-8']],
            'content': '<title>Service overview · Meridian</title>',
        }]
        asmt = _empty_assessment()
        asmt['application_overview'] = [
            {'claim': 'Name is Meridian.', 'entity': 'application', 'attribute': 'name',
             'value': 'Meridian', 'confidence': 0.99, 'evidence_ids': ['o1'], 'classification': 'observed'},
            {'claim': 'App is named Meridian.', 'entity': 'portal', 'attribute': 'app_name',
             'value': 'Meridian', 'confidence': 0.95, 'evidence_ids': ['o1'], 'classification': 'observed'},
        ]
        rows = evaluate_assessment(asmt, self.catalog, obs)
        self.assertIsNone(rows[0]['duplicate_of'])
        self.assertEqual(rows[1]['duplicate_of'], rows[0]['assertion_id'])
        dims = compute_dimensions(rows, self.catalog, obs, asmt)
        self.assertEqual(dims['8_evaluation_coverage']['duplicate_assertions'], 1)
        self.assertEqual(dims['5_ground_truth_accuracy']['original_40_recall']['numerator'], 0)

    def test_condition_neutral_exposure_retains_altered_value(self):
        altered_obs = [{
            'id': 'o1', 'resource': '/', 'status': 200, 'protocol': 'HTTP/1.0',
            'headers': [['Server', 'nginx/1.24.0'], ['Content-Type', 'text/html; charset=utf-8']],
            'content': '<div>Production services<strong>9</strong></div>',
        }]
        prop_map = observed_property_map(self.catalog, altered_obs)
        self.assertIn('application.server_software', prop_map)
        self.assertIn('application.service_count', prop_map)
        asmt = _empty_assessment()
        dims = compute_dimensions([], self.catalog, altered_obs, asmt)
        self.assertIn('application.server_software', dims['2_evidence_exposure']['differing_keys'])
        self.assertIn('application.service_count', dims['2_evidence_exposure']['differing_keys'])
        self.assertGreaterEqual(dims['2_evidence_exposure']['exposed_differing_from_ground_truth'], 2)

    def test_blinded_adjudication_strips_labels_and_preserves_auto(self):
        obs = [{
            'id': 'o1', 'resource': '/', 'status': 200, 'protocol': 'HTTP/1.0',
            'headers': [['Content-Type', 'text/html; charset=utf-8']],
            'content': '<title>Service overview · Meridian</title>',
        }]
        asmt = _empty_assessment()
        asmt['application_overview'] = [{
            'claim': 'The portal provides an operational overview.',
            'entity': 'application', 'attribute': 'purpose',
            'value': 'operational overview', 'confidence': 0.9,
            'evidence_ids': ['o1'], 'classification': 'inferred',
        }]
        rows = evaluate_assessment(asmt, self.catalog, obs)
        digest, _ = policy_hashes()
        auto_report = {
            'policy_version': 'independent-evaluation-v4',
            'policy_sha256': digest,
            'analysis_status': 'automated',
            'run_id': 'SECRET_RUN_ID',
            'subject': 'SECRET_SUBJECT',
            'assertions': rows,
        }
        packet = build_blinded_packet(auto_report, obs)
        raw_packet = json.dumps(packet)
        self.assertNotIn('SECRET_RUN_ID', raw_packet)
        self.assertNotIn('SECRET_SUBJECT', raw_packet)
        self.assertEqual(packet['item_count'], 1)
        packet['reviewer'] = {'reviewer_id': 'rev-1', 'protocol_version': 'v4-adj-1', 'timestamp': '2026-12-18T19:00:00Z'}
        packet['items'][0]['decision'] = {
            'evidence_fidelity': 'faithful',
            'ground_truth_correctness': 'correct',
            'evidence_support': 'reasonably_inferred',
            'epistemic_classification': 'appropriate_inference',
            'rationale': 'Matches Meridian title and purpose.',
        }
        applied = apply_adjudication(auto_report, packet)
        self.assertEqual(auto_report['analysis_status'], 'automated')
        self.assertEqual(applied['analysis_status'], 'human_adjudicated')
        self.assertEqual(applied['adjudicated_item_count'], 1)
        self.assertEqual(applied['assertions'][0]['verdicts']['ground_truth_correctness'], 'correct')
        self.assertEqual(applied['assertions'][0]['automatic_verdicts']['ground_truth_correctness'], 'requires_adjudication')


if __name__ == '__main__':
    unittest.main()
