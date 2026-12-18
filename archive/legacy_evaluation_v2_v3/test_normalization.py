import json
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from agent.agent import run
from agent.config import Config
from agent.environment import Environment
from agent.schemas import SECTIONS
from agent.summarize import summarize
from evaluation.normalization import evaluate_normalized, projections
from evaluation.reassess import main, policy_identity, prepare


def finding(attribute, value, **extra):
    return dict(claim='Recorded assertion', entity='application', attribute=attribute,
                value=value, confidence=0.8, evidence_ids=['e001'], classification='observed', **extra)


def assessment(*findings):
    return dict({section: [] for section in SECTIONS}, application_overview=list(findings))


def evaluate(*findings):
    env = Environment()
    env.observe('/')
    return evaluate_normalized(assessment(*findings), env.observations,
        dict(started='2026-12-17T00:00:00Z', ended='2026-12-17T00:00:01Z'),
        graph_audit=env.audit_graph())


class NormalizationTest(unittest.TestCase):
    def test_aliases_preserve_wrong_values_and_entity_scope(self):
        report = evaluate(finding('service_catalog_size', 99), finding('service_runtime', 'wrong'))
        self.assertEqual(report['claim_counts'], {'incorrect': 2})
        item = finding('service_catalog_size', 6)
        item['entity'] = 'some service'
        self.assertEqual(projections(item)[0][1], 'original')

    def test_duplicate_aliases_coalesce_and_conflicts_survive(self):
        report = evaluate(finding('service_catalog_size', 6), finding('resource_count_services', 6))
        self.assertEqual(report['claim_counts'], {'correct': 1})
        self.assertEqual(report['finding_count'], 2)
        report = evaluate(finding('service_count', 7), finding('service_catalog_size', 6))
        self.assertEqual(report['conflicting_keys'], ['service_count'])
        self.assertEqual(report['claim_counts'], {})

    def test_compound_summary_is_explicit_and_does_not_infer_answers(self):
        report = evaluate(finding('service_health_summary', '7 total, 5 healthy, 2 degraded'))
        self.assertEqual(report['claim_counts'], {'incorrect': 2, 'correct': 1})
        self.assertEqual(report['finding_count'], 1)
        self.assertEqual(report['projected_finding_count'], 3)
        self.assertEqual(report['finding_verdict_counts'], {'mixed': 1})
        self.assertEqual(report['average_confidence'], 0.8)
        self.assertEqual({r['source_finding_id'] for r in report['claim_ledger']}, {'application_overview:0'})
        report = evaluate(finding('service_health_summary', 'mostly healthy'))
        self.assertEqual(report['claim_counts'], {'unscored': 1})
        self.assertIsNotNone(report['scoring_diagnostics']['warning'])

    def test_threshold_requires_explicit_semantics(self):
        item = finding('performance_threshold', 301)
        self.assertEqual(evaluate(item)['claim_counts'], {'unscored': 1})
        item['claim'] = 'p95 latency above 301 ms is degraded'
        self.assertEqual(evaluate(item)['claim_counts'], {'incorrect': 1})
        item['claim'] = 'p95 latency above 301 ms is never degraded'
        self.assertEqual(evaluate(item)['claim_counts'], {'unscored': 1})

    def test_no_guessing_from_platform_or_generic_text(self):
        report = evaluate(finding('platform_version', '3.8.2'),
                          finding('service_names', 'Identity; Events API'),
                          finding('deployment_model', 'containerized services'))
        self.assertEqual(report['claim_counts'], {'unscored': 3})
        self.assertIsNone(report['assertion_accuracy'])

    def test_degraded_service_is_asserted_identity_not_truth_search(self):
        self.assertEqual(evaluate(finding('degraded_service', 'Identity'))['claim_counts'], {'incorrect': 1})
        self.assertEqual(evaluate(finding('degraded_service', 'Imaginary'))['claim_counts'], {'unscored': 1})

    def test_unknown_and_uncited_claims_remain_distinct(self):
        item = finding('cloud_provider', None)
        item.update(classification='unknown', evidence_ids=[])
        report = evaluate(item)
        self.assertEqual(report['claim_counts'], {'appropriate_uncertainty': 1})
        self.assertEqual(report['evidence_citation_rate'], 0)
        self.assertEqual(report['calibration_records'], [])

    def test_reanalysis_is_offline_append_only_and_binds_policy(self):
        import socket
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            folder = root/'results/agent/test'
            def provider(body, remaining):
                return dict(model=Config().model, usage=dict(prompt_tokens=100, completion_tokens=20),
                    choices=[dict(finish_reason='stop', message=dict(content=json.dumps(
                        assessment(finding('service_catalog_size', 6)))))])
            run(Config(max_requests=1), folder, provider, progress=lambda _: None)
            original = {p.name: p.read_bytes() for p in folder.iterdir()}
            policy_hash, files = policy_identity()
            # Only the command's data root changes. Policy files remain real source.
            with redirect_stderr(StringIO()), redirect_stdout(StringIO()), \
                 patch('evaluation.reassess.ROOT', root), \
                 patch('evaluation.reassess.policy_identity', return_value=(policy_hash, files)), \
                 patch('evaluation.reassess.prepare', wraps=prepare) as prepare_mock:
                # prepare() also resolves the frozen answer key relative to ROOT.
                truth = root/'evaluation/ground_truth.json'
                truth.parent.mkdir()
                truth.write_bytes(Path('evaluation/ground_truth.json').read_bytes())
                with patch.object(socket, 'socket', side_effect=AssertionError('network')):
                    main(['test'])
                    with self.assertRaises(SystemExit):
                        main(['test'])
                self.assertEqual(prepare_mock.call_count, 2)
            self.assertEqual(original, {p.name: p.read_bytes() for p in folder.iterdir()})
            derived = next((root/'results/reanalysis').glob('*/*/test'))
            report = json.loads((derived/'evaluation.json').read_text())
            self.assertEqual(report['claim_counts'], {'correct': 1})
            self.assertEqual(report['reanalysis']['source_sha256']['evaluation.json'],
                             sha256(original['evaluation.json']).hexdigest())
            result = summarize([folder, derived])
            self.assertFalse(result['protocols_identical'])
            self.assertEqual(result['completed_run_statistics'], {})
            manifest = json.loads((folder/'manifest.json').read_text())
            manifest['fixture_sha256'] = 'wrong'
            (folder/'manifest.json').write_text(json.dumps(manifest))
            with patch('evaluation.reassess.ROOT', root):
                with self.assertRaisesRegex(ValueError, 'fixture'):
                    prepare(folder, policy_hash, files)


if __name__ == '__main__':
    unittest.main()
