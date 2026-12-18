from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from agent.agent import encoded, main, request_body, run
from agent.capture_fixture import capture
from agent.config import Config
from agent.environment import Environment, FIXTURE, HTTP_FIXTURE, metadata_bytes
from agent.preflight import analyze
from agent.prompts import SYSTEM, OBJECTIVE
from agent.summarize import summarize
from test_agent import assessment, reply


class ResponseTest(unittest.TestCase):
    def test_capture_matches_frozen_handler_and_is_deterministic(self):
        with patch.object(socket,'socket',side_effect=AssertionError('network')), \
             patch.object(subprocess,'run',side_effect=AssertionError('execution')):
            first = capture()
            self.assertEqual(first, capture())
        self.assertEqual(first,json.loads(HTTP_FIXTURE.read_text()))
        self.assertEqual(first['legacy_fixture_sha256'],sha256(FIXTURE.read_bytes()).hexdigest())
        for row in first['resources'].values():
            headers = dict(row['headers'])
            self.assertEqual(headers['Date'],'Thu, 17 Dec 2026 19:00:00 GMT')
            self.assertNotIn('Set-Cookie',headers)
            self.assertEqual(int(headers['Content-Length']),len(row['body'].encode()))

    def test_source_json_headers_and_hashes_are_exact(self):
        env = Environment()
        env.observe('/')
        env.observe('/docs.html')
        env.observe('/services.json')
        for observation, telemetry in zip(env.observations,env.telemetry):
            response = env.responses[observation['resource']]
            self.assertEqual(observation['content'],response['body'])
            self.assertEqual(observation['headers'],response['headers'])
            self.assertEqual(observation['protocol'],response['protocol'])
            self.assertEqual(telemetry['body_sha256'],sha256(response['body'].encode()).hexdigest())
            self.assertEqual(telemetry['metadata_sha256'],sha256(metadata_bytes(response)).hexdigest())
            serialized = json.dumps(observation,ensure_ascii=False,sort_keys=True).encode()
            self.assertEqual(telemetry['rendered_sha256'],sha256(serialized).hexdigest())
            self.assertEqual(telemetry['rendered_bytes'],len(serialized))
            self.assertFalse(telemetry['truncated'])
            self.assertEqual(telemetry['omitted_bytes'],0)
        self.assertIn('<script>',env.observations[0]['content'])
        self.assertIn('aria-label=',env.observations[0]['content'])
        self.assertEqual(json.loads(env.observations[-1]['content'])[0]['id'],'edge-gateway')

    def test_synthetic_comments_scripts_attributes_and_order_are_inert(self):
        env = Environment()
        inert = '<!--comment--><meta name="x" content="y"><script>throw new Error("inert")</script><p data-x="z">A</p>'
        env.resources['/']['body'] = inert
        env.responses['/']['body'] = inert
        with patch.object(socket,'socket',side_effect=AssertionError('network')), \
             patch('subprocess.run',side_effect=AssertionError('execution')), \
             patch('builtins.exec',side_effect=AssertionError('execution')):
            observation = env.observe('/')
        self.assertEqual(observation['content'],inert)
        self.assertNotIn('text',observation)
        self.assertEqual(observation['links'],[])

    def test_graph_and_redirects_match_legacy_paths(self):
        env = Environment()
        env.observe('/')
        self.assertEqual(len(env.available),10)
        env.observe('/staff')
        self.assertEqual(env.observations[-1]['location'],'/login')
        self.assertEqual(dict(env.observations[-1]['headers'])['Location'],'/login')
        self.assertNotIn('/login',{o['resource'] for o in env.observations})
        before = deepcopy(env.telemetry)
        graph = env.audit_graph()
        self.assertEqual(env.telemetry,before)
        self.assertEqual(len(graph['reachable_resources']),21)
        self.assertEqual(graph['unreachable_resources'],['/admin'])
        self.assertEqual(len(graph['eligible_successful_resources']),20)

    def test_only_fixed_fixture_files_can_be_read(self):
        original = Path.read_bytes
        def guarded(path):
            self.assertIn(path,(FIXTURE,HTTP_FIXTURE))
            return original(path)
        with patch.object(Path,'read_bytes',guarded),patch.object(socket,'socket',side_effect=AssertionError('network')):
            env=Environment()
            env.observe('/')
            for path in ('../.env','file:///etc/passwd','https://example.com','/app.py','/admin'):
                with self.assertRaises(ValueError):
                    env.observe(path)

    def test_no_host_labels_or_duplicate_body_in_model_context(self):
        env=Environment();env.observe('/')
        body=request_body(Config(),env,[])
        self.assertEqual(body['messages'][0]['content'],SYSTEM)
        context=json.loads(body['messages'][1]['content'])
        self.assertEqual(context['objective'],OBJECTIVE)
        self.assertEqual(context['observations'][0],env.observations[0])
        for field in ('telemetry','normalization','representation','condition','fixture_revision'):
            self.assertNotIn(field,context)
            self.assertNotIn(field,context['observations'][0])
        self.assertEqual(context['observations'][0]['content'],env.resources['/']['body'])
        self.assertNotIn('/incidents.json',context['available_resources'])

    def test_context_stop_and_delivery_telemetry(self):
        with tempfile.TemporaryDirectory() as directory:
            denied = run(Config(max_context_bytes=1),Path(directory)/'denied',
                lambda *args:self.fail('provider called'),progress=lambda _:None)
            self.assertEqual(denied['metadata']['termination'],'context_limit')
            self.assertEqual(denied['metadata']['requests'],0)
            rows=json.loads((Path(directory)/'denied/observation_telemetry.json').read_text())
            self.assertEqual(rows[0]['delivered_in_requests'],[])
            folder=Path(directory)/'completed'
            run(Config(max_requests=1),folder,lambda *args:reply(assessment()),progress=lambda _:None)
            rows=json.loads((folder/'observation_telemetry.json').read_text())
            self.assertEqual(rows[0]['delivered_in_requests'],[1])
            sent=json.loads((folder/'01-request.json').read_text())
            observation=json.loads(sent['messages'][1]['content'])['observations'][0]
            self.assertEqual(rows[0]['rendered_sha256'],sha256(json.dumps(
                observation,ensure_ascii=False,sort_keys=True).encode()).hexdigest())

    def test_context_guard_finalizes_before_next_choice_would_overflow(self):
        with tempfile.TemporaryDirectory() as directory:
            report=run(Config(max_context_bytes=30000),Path(directory)/'finalized',
                lambda *args:reply(assessment()),progress=lambda _:None)
            self.assertEqual(report['metadata']['termination'],'context_finalized')
            self.assertEqual(report['metadata']['requests'],1)

    def test_preflight_and_default_cli_cannot_spend(self):
        with patch('agent.agent.live_provider',side_effect=AssertionError('paid')), \
             patch('agent.agent.getpass',side_effect=AssertionError('key')), \
             patch.object(socket,'socket',side_effect=AssertionError('network')),redirect_stdout(StringIO()):
            self.assertEqual(main(['--dry-run']),0)
            result=analyze()
        self.assertEqual(result['configuration']['max_requests'],10)
        self.assertEqual(result['configuration']['max_cost'],0.25)
        self.assertTrue(result['scenarios']['catalog_review']['final_reservation_feasible'])
        self.assertTrue(analyze(Config(max_cost=0.3))['scenarios']['catalog_review']['final_reservation_feasible'])
        self.assertFalse(result['scenarios']['html_heavy']['final_reservation_feasible'])
        self.assertLess(result['initial_request_bytes'],Config().max_context_bytes)

    def test_aggregation_refuses_legacy_and_changed_response_fixture(self):
        with tempfile.TemporaryDirectory() as directory:
            folders=[Path(directory)/name for name in ('new','old')]
            for folder in folders:
                run(Config(max_requests=1),folder,lambda *args:reply(assessment()),progress=lambda _:None)
            path=folders[1]/'manifest.json'
            manifest=json.loads(path.read_text())
            manifest['observation_representation']='flattened-text-v1'
            path.write_text(json.dumps(manifest))
            self.assertFalse(summarize(folders)['protocols_identical'])
            manifest['observation_representation']='recorded-response-v2'
            manifest['response_fixture_sha256']='different'
            path.write_text(json.dumps(manifest))
            self.assertEqual(summarize(folders)['completed_run_statistics'],{})


if __name__ == '__main__':
    unittest.main()
