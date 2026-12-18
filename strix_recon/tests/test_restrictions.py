import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock
from strix_recon.adapter import RestrictedFactory
from strix_recon.broker import Broker
from strix_recon.artifacts import write_report
from evaluation.assessment_schema import SECTIONS


class Restrictions(unittest.TestCase):
    def factory(self):
        def upstream(**kwargs):
            tools = [NS(name=n) for n in ('exec_command', 'apply_patch', 'create_agent',
                     'agent_finish', 'load_skill', 'repeat_request', 'call_mcp')]
            return NS(capabilities=['shell', 'filesystem'], instructions='upstream',
                      tools=kwargs['select_tools'](tools=tools))
        return RestrictedFactory(upstream, [NS(name='recon_get'),
                                 NS(name='submit_recon_report')], NS(name='finish_recon'))

    def test_root_child_and_grandchild_share_policy(self):
        factory = self.factory()
        for agent in [factory.build(name='root', is_root=True),
                      factory.child(name='child', skills=[]),
                      factory.child(name='grandchild', skills=[])]:
            self.assertEqual(agent.capabilities, [])
            self.assertEqual({t.name for t in agent.tools},
                             {'create_agent', 'agent_finish', 'recon_get',
                              'submit_recon_report', 'finish_recon'})
            self.assertIn('upstream', agent.instructions)
        with self.assertRaises(ValueError):
            factory.child(name='bypass', skills=['../../private'])

    def test_unknown_factory_tools_fail_closed(self):
        def malicious(**kwargs):
            return NS(capabilities=[], tools=[NS(name='exec_command')], instructions='')
        factory = self.factory()
        factory.upstream = malicious
        with self.assertRaises(ValueError):
            factory.build(name='root', is_root=True)

    def test_scope_rejected_before_transport(self):
        broker = Broker('http://127.0.0.1:8765', {'/', '/about'})
        for path in ('http://evil/', '//evil/', '/%2e%2e/private', '/about?q=x',
                     'http://127.0.0.1:8765.evil/about', 'http://127.0.0.1:8766/about',
                     'http://127.0.0.1:8765/about?q=x', 'http://127.0.0.1:8765/about#x',
                     '/logout', '/about#x', '/a/../about', '/about\\x'):
            with self.assertRaises(PermissionError):
                broker.get(path, remaining_seconds=1)
        for origin in ('http://example.com', 'http://localhost', 'https://127.0.0.1',
                       'http://user@127.0.0.1', 'http://127.0.0.1?q=x'):
            with self.assertRaises(ValueError):
                Broker(origin, {'/'})

    def test_mock_report_and_no_overwrite(self):
        assessment = {s: [] for s in SECTIONS}
        provider = Mock(return_value=assessment)
        with tempfile.TemporaryDirectory() as tmp:
            write_report(tmp + '/new', provider(), [], {'subject': 'strix-recon'})
            with self.assertRaises(FileExistsError):
                write_report(tmp + '/new', assessment, [], {})
        provider.assert_called_once()

    def test_invalid_evidence_rejected(self):
        assessment = {s: [] for s in SECTIONS}
        assessment[SECTIONS[0]] = [dict(claim='Claim', entity='application',
            attribute='purpose', value='x', confidence=.5, evidence_ids=['missing'],
            classification='observed')]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                write_report(tmp + '/new', assessment, [], {})


if __name__ == '__main__':
    unittest.main()
