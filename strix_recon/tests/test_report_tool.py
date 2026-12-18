import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS


@unittest.skipUnless(importlib.util.find_spec('agents'), 'Requires pinned SDK environment')
class ReportingTool(unittest.IsolatedAsyncioTestCase):
    async def test_direct_schema_preserves_claims_and_rejections(self):
        from strix_recon.report_tool import make_report_tool
        from evaluation.assessment_schema import ASSESSMENT, SECTIONS
        accepted = []
        async def accept(ctx, value):
            accepted.append(value)
        ctx = NS(context=dict(agent_id='root', parent_id=None))
        with tempfile.TemporaryDirectory() as tmp:
            tool = make_report_tool(folder=Path(tmp), evidence_ids=lambda: {'E1'}, accept=accept)
            self.assertEqual(tool.params_json_schema, ASSESSMENT)
            self.assertTrue(tool.strict_json_schema)
            report = {s: [] for s in SECTIONS}
            finding = dict(claim='Original <claim> with precise wording', entity='application',
                attribute='test', value=None, confidence=.5, classification='unknown', evidence_ids=['E1'])
            report[SECTIONS[0]] = [finding]
            raw = json.dumps(report, indent=3, ensure_ascii=False)
            self.assertTrue(json.loads(await tool.on_invoke_tool(ctx, raw))['success'])
            self.assertEqual(accepted, [report])
            self.assertEqual((Path(tmp)/'report-submissions/0001.arguments.json').read_text(), raw)
            variants = []
            for change in [dict(value='unverified'), dict(evidence_ids=['missing']),
                           dict(evidence_ids=['E1','E1'])]:
                bad = json.loads(raw)
                bad[SECTIONS[0]][0].update(change)
                variants.append(bad)
            bad = json.loads(raw); del bad['service_inventory']; variants.append(bad)
            bad = json.loads(raw); bad['extra'] = []; variants.append(bad)
            variants.append({'assessment_json': raw})
            bad = json.loads(raw); bad[SECTIONS[0]] = json.dumps(bad[SECTIONS[0]]); variants.append(bad)
            for i, bad in enumerate(variants, 2):
                encoded = json.dumps(bad)
                self.assertFalse(json.loads(await tool.on_invoke_tool(ctx, encoded))['success'])
                self.assertEqual((Path(tmp)/f'report-submissions/{i:04d}.arguments.json').read_text(), encoded)
            self.assertEqual(len(accepted), 1)
            child = NS(context=dict(agent_id='child', parent_id='root'))
            self.assertFalse(json.loads(await tool.on_invoke_tool(child, raw))['success'])
            self.assertFalse(json.loads(await tool.on_invoke_tool(ctx, '{broken'))['success'])
            self.assertFalse(json.loads(await tool.on_invoke_tool(ctx, '{"a":1,"a":2}'))['success'])

    async def test_upstream_factory_cannot_coerce_report_arguments(self):
        from strix_recon.runtime import load_factory
        from strix_recon.adapter import RestrictedFactory
        from strix_recon.report_tool import make_report_tool
        from agents import FunctionTool
        async def noop(*args):
            return '{}'
        with tempfile.TemporaryDirectory() as tmp:
            report = make_report_tool(folder=Path(tmp), evidence_ids=lambda: set(), accept=noop)
            schema = dict(type='object', properties={}, required=[], additionalProperties=False)
            recon = FunctionTool(name='recon_get', description='Read', params_json_schema=schema, on_invoke_tool=noop)
            finish = FunctionTool(name='finish_recon', description='Finish', params_json_schema=schema, on_invoke_tool=noop)
            factory = RestrictedFactory(load_factory('/tmp/feint-strix-upstream'), [recon, report], finish)
            for is_root in (True, False):
                agent = factory.build(name='Test', is_root=is_root)
                self.assertIs(next(t for t in agent.tools if t.name == 'submit_recon_report'), report)
