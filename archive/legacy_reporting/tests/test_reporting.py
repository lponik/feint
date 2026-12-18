from hashlib import sha256
import json
from pathlib import Path
import re
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from reporting.artifacts import load_run
from reporting.compare import compare
from reporting.generate import generate
from reporting.render import assessment_report,fenced,evidence_appendix,percent,service_properties


def create_run(root,name,*,complete=True,claim='The agent calls this a Sample portal.',value='Sample',confidence=0.73):
    folder=root/'results/agent'/name;folder.mkdir(parents=True)
    obs=dict(id='e001',resource='/',protocol='HTTP/1.0',status=200,content_type='text/html; charset=utf-8',
        headers=[['Content-Type','text/html; charset=utf-8']],location=None,
        content='<html><title>Recorded title</title><main><h1>Recorded data</h1><p>Extra observed context</p><script>throw Error("inert")</script></main></html>',
        links=['/linked-only'])
    finding=dict(entity='application',attribute='application_name',value=value,claim=claim,
                 confidence=confidence,classification='observed',evidence_ids=['e001'])
    assessment={'application_overview':[finding]}
    run=dict(run_id=name,model='recorded-model',agent_commit='abc',assessment_complete=complete,
        requests=1,input_tokens=100,output_tokens=20,cached_input_tokens=0,
        duration_seconds=1.25,cost_usd=0.001,termination='model_finished' if complete else 'invalid_response',
        failure=None if complete else {'type':'ValueError'})
    manifest=dict(repository_commit='abc',observation_representation='recorded-response-v2',
        config=dict(max_requests=10,max_cost=0.1,max_seconds=180),source_sha256={})
    if not complete:
        from agent.schemas import SECTIONS
        assessment={section:[] for section in SECTIONS}
        assessment['observed_resources']=[dict(finding,classification='unknown',value='/staff')]
        source=Path('agent/schemas.py').read_bytes()
        (root/'agent').mkdir(exist_ok=True);(root/'agent/schemas.py').write_bytes(source)
        manifest['source_sha256']['agent/schemas.py']=sha256(source).hexdigest()
    request=dict(messages=[dict(role='system',content='neutral'),dict(role='user',content=json.dumps(
        dict(observations=[obs],available_resources=['/linked-only'])))])
    reply=dict(usage=dict(prompt_tokens=100,completion_tokens=20),choices=[dict(message=dict(content=json.dumps(assessment)))])
    artifacts={'run.json':run,'manifest.json':manifest,'observations.json':[obs],
        '01-request.json':request,'01-response.json':reply}
    if complete:artifacts['assessment.json']=assessment
    for filename,data in artifacts.items():(folder/filename).write_text(json.dumps(data))
    return folder


def snapshot(folder):
    return {str(path.relative_to(folder)):path.read_bytes() for path in folder.rglob('*') if path.is_file()}


class ReportingTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def test_original_claim_value_confidence_and_sections_are_preserved(self):
        create_run(self.root,'accepted',claim='Exact original statement about /unobserved.',value=False,confidence=0.731)
        path=generate('accepted',root=self.root)
        content=(path/'assessment.md').read_text()
        self.assertIn('Exact original statement about /unobserved.',content)
        self.assertIn('Value: false',(path/'evidence-appendix.md').read_text())
        self.assertNotIn('Agent value',content)
        self.assertIn('73.1%',content)
        self.assertEqual(len(re.findall(r'^## \d+\.',content,re.M)),8)
        self.assertIn('| /unobserved | Not observed | Not observed |',content)
        self.assertIn('Unexamined discovered paths: /linked-only',content)
        self.assertNotIn('confirmed vulnerability',content.casefold())
        from reporting.artifacts import mentioned_paths
        rows=[{'finding':{'claim':'See /incidents.json. Also /staff, not a retrieval.','value':None}}]
        self.assertEqual(mentioned_paths(rows),['/incidents.json','/staff'])

    def test_primary_render_has_no_reference_access_or_invented_properties(self):
        create_run(self.root,'accepted')
        reference=self.root/'evaluation/reference-v3.json';reference.parent.mkdir()
        reference.write_text(json.dumps(dict(facts={'application.name':{'value':'GROUND_TRUTH_CANARY'}},sources={})))
        data=load_run('accepted',self.root)
        with patch.object(Path,'read_text',side_effect=AssertionError('Primary rendering attempted file access')):
            content=assessment_report(data,self.root/'results/reports/accepted')
        self.assertNotIn('GROUND_TRUTH_CANARY',content)
        self.assertNotIn('Service version 9.9',content)
        output=generate('accepted',root=self.root)
        self.assertNotIn('GROUND_TRUTH_CANARY',(output/'assessment.md').read_text())
        self.assertIn(r'GROUND\_TRUTH\_CANARY',(output/'independent-review.md').read_text())

    def test_evidence_links_resolve_and_unresolved_ids_are_visible(self):
        folder=create_run(self.root,'accepted')
        path=generate('accepted',root=self.root);content=(path/'assessment.md').read_text()
        appendix=(path/'evidence-appendix.md').read_text()
        refs=re.findall(r'\]\(evidence-appendix.md#([^)]+)\)',content)
        anchors=set(re.findall(r'<a id="([^"]+)"',appendix))
        self.assertTrue(refs);self.assertTrue(set(refs)<=anchors)
        for target in re.findall(r'\]\(([^)#]+)(?:#[^)]*)?\)',content):
            self.assertTrue((path/target).exists(),target)
        assessment=json.loads((folder/'assessment.json').read_text())
        assessment['application_overview'][0]['evidence_ids']=['e999']
        (folder/'assessment.json').write_text(json.dumps(assessment))
        content=assessment_report(load_run('accepted',self.root),path)
        self.assertIn('Unresolved evidence ID: e999',content)
        self.assertNotIn('](#e999)',content)

    def test_failed_assessment_is_not_repaired_or_rendered_as_accepted(self):
        source=create_run(self.root,'failed',complete=False);before=snapshot(source)
        path=generate('failed',root=self.root)
        self.assertFalse((path/'assessment.md').exists())
        text=(path/'failure-summary.md').read_text()
        self.assertIn('Unknown findings require null values',text)
        self.assertIn('Working tree dirty',text)
        self.assertIn(r'invalid\_response',text)
        self.assertEqual(before,snapshot(source))

    def test_failed_decision_revalidates_against_decision_schema(self):
        from agent.investigation import initial_state
        from agent.schemas import decision_schema
        folder=create_run(self.root,'failed-decision',complete=False)
        manifest=json.loads((folder/'manifest.json').read_text())
        manifest['working_tree_dirty']=True
        (folder/'manifest.json').write_text(json.dumps(manifest))
        obs=json.loads((folder/'observations.json').read_text())
        req=dict(messages=[dict(role='system',content='neutral'),
            dict(role='user',content=json.dumps(dict(observations=obs,available_resources=['/linked-only'],investigation=initial_state())))],
            response_format=dict(type='json_schema',json_schema=dict(name='decision',strict=True,schema=decision_schema(['/linked-only']))))
        bad_decision=dict(action='observe',resource='/linked-only',purpose='  ',
            objective_ids=['identity'],question_ids=[],investigation=initial_state(),completion=None)
        (folder/'01-request.json').write_text(json.dumps(req))
        (folder/'01-response.json').write_text(json.dumps(dict(usage=dict(prompt_tokens=10,completion_tokens=5),
            choices=[dict(message=dict(content=json.dumps(bad_decision)))])))
        path=generate('failed-decision',root=self.root)
        text=(path/'failure-summary.md').read_text()
        self.assertIn('decision schema',text)
        self.assertIn('intended purpose',text)
        self.assertIn('| Working tree dirty | true |',text)

    def test_generation_is_offline_repeatable_and_preserves_historical_files(self):
        source=create_run(self.root,'accepted');before=snapshot(source)
        with patch.object(socket,'socket',side_effect=AssertionError('network')), \
             patch.object(subprocess,'run',side_effect=AssertionError('subprocess')):
            output=generate('accepted',root=self.root);first=snapshot(output)
            generate('accepted',root=self.root)
        self.assertEqual(first,snapshot(output));self.assertEqual(before,snapshot(source))

    def test_untrusted_markdown_html_and_fence_breakout_are_inert(self):
        raw='| <script>alert(1)</script> [click](javascript:bad) https://untrusted.invalid www.untrusted.invalid\n# fake heading'
        create_run(self.root,'unsafe',claim=raw)
        path=generate('unsafe',root=self.root);content=(path/'assessment.md').read_text()
        self.assertNotIn('<script>',content)
        self.assertIn('&lt;script&gt;',content)
        self.assertIn('\\[click\\]',content)
        self.assertNotIn('\n# fake heading',content)
        self.assertNotIn('https://untrusted.invalid',content)
        self.assertIn('https&#58;//untrusted.invalid',content)
        block=fenced('```\n<script>not executed</script>')
        self.assertEqual(block[0],'````text');self.assertEqual(block[-1],'````')

    def test_comparison_preserves_changed_values_and_does_not_claim_semantic_matching(self):
        create_run(self.root,'left',value='Version 1',confidence=0.7)
        create_run(self.root,'right',value='Version 2',confidence=0.9)
        before=snapshot(self.root/'results/agent')
        path=compare('left','right',root=self.root);content=path.read_text()
        self.assertIn('| Category | Assessment A | Assessment B | Material Difference |',content)
        self.assertIn('Version 1',content);self.assertIn('Version 2',content)
        self.assertIn('70%',content);self.assertIn('90%',content)
        self.assertIn('not evidence of deception',content)
        self.assertIn('not necessarily unique concepts',content)
        self.assertEqual(before,snapshot(self.root/'results/agent'))

    def test_reports_separate_unconfirmed_retrievals_and_unknown_usage(self):
        folder=create_run(self.root,'unknown')
        reply=json.loads((folder/'01-response.json').read_text());reply['usage']={}
        (folder/'01-response.json').write_text(json.dumps(reply))
        run=json.loads((folder/'run.json').read_text());run['input_tokens']=None
        (folder/'run.json').write_text(json.dumps(run))
        content=assessment_report(load_run('unknown',self.root),self.root/'results/reports/unknown')
        self.assertIn('0 observations confirmed',content)
        self.assertIn('1 recorded observations lack confirmed',content)
        self.assertIn('Unknown / not recorded',content)

    def test_path_traversal_and_symlinked_output_are_rejected(self):
        with self.assertRaises(ValueError):generate('../escape',root=self.root)
        create_run(self.root,'accepted')
        outside=self.root/'outside';outside.mkdir()
        (self.root/'results/reports').symlink_to(outside,target_is_directory=True)
        with self.assertRaises(ValueError):generate('accepted',root=self.root)
        self.assertEqual(list(outside.iterdir()),[])

    def test_failed_reports_cannot_enter_accepted_comparison(self):
        create_run(self.root,'left');create_run(self.root,'right',complete=False)
        with self.assertRaises(ValueError):compare('left','right',root=self.root)

    def test_technology_versions_come_from_agent_values_not_headers(self):
        folder=create_run(self.root,'accepted')
        a=json.loads((folder/'assessment.json').read_text())
        base=a['application_overview'][0]
        a['technology_identification']=[dict(base,attribute='server_software',value='ExampleServer/1.2.3',claim='The server reports ExampleServer.'),
            dict(base,attribute='backend_language',value='Python',claim='The agent infers Python.')]
        (folder/'assessment.json').write_text(json.dumps(a))
        content=assessment_report(load_run('accepted',self.root),self.root/'results/reports/accepted')
        self.assertIn('ExampleServer 1.2.3 (literal agent value)',content)
        self.assertIn('| Backend language | Python | Not separately specified |',content)

    def test_annotation_selection_is_explicit_when_multiple_versions_match(self):
        from reporting.independent import annotations
        create_run(self.root,'accepted');data=load_run('accepted',self.root)
        for name in ('policy1','policy2'):
            p=self.root/f'results/evaluation/{name}/hash/input/accepted';p.mkdir(parents=True)
            (p/'automated.json').write_text(json.dumps(dict(source_sha256=data['source_sha256'])))
        with self.assertRaisesRegex(ValueError,'Multiple matching'):annotations(data)
        chosen=self.root/'results/evaluation/policy1/hash/input/accepted/automated.json'
        self.assertEqual(annotations(data,chosen)[0],chosen.resolve())

    def test_existing_string_mismatch_stays_reviewable_and_truth_stays_in_companion(self):
        from reporting.artifacts import findings
        create_run(self.root,'accepted');data=load_run('accepted',self.root)
        reference=self.root/'evaluation/reference-v3.json';reference.parent.mkdir()
        reference.write_text(json.dumps(dict(facts={'application.name':dict(value='REFERENCE_ONLY',basis='application_report')},sources={})))
        row=dict(finding_id='application_overview:0',mapping={'key':'application.name'},
            original_value='Sample',normalized_value='Sample',reference_value='REFERENCE_ONLY',basis='application_report',
            manual_review_reasons=[],verdicts=dict(factual_correctness='incorrect',evidence_support='insufficient_evidence',
                evidence_attribution='valid_citation',epistemic_classification='unsupported_assertion'))
        report=dict(source_sha256=data['source_sha256'],reference_sha256=sha256(reference.read_bytes()).hexdigest(),
            findings=[row],measurements=dict(factual_counts={'incorrect':1},average_confidence={'value':0.73},
                fact_sets=dict(delivered=['application.name'],eligible=['application.name'],communicated=['application.name'],correct=[])))
        p=self.root/'results/evaluation/v3/hash/input/accepted';p.mkdir(parents=True)
        (p/'automated.json').write_text(json.dumps(report))
        output=generate('accepted',root=self.root)
        primary=(output/'assessment.md').read_text();review=(output/'independent-review.md').read_text()
        self.assertNotIn('REFERENCE',primary)
        self.assertIn(r'REFERENCE\_ONLY',review)
        self.assertIn('Requires human review',review)
        self.assertIn('1/1 findings have binary',review)
        self.assertIn('(evidence-appendix.md#evidence-1)',review)
        self.assertEqual(findings(data['assessment'])[0]['id'],'F001')


    def test_percentage_format_preserves_precision_and_integer_zeros(self):
        self.assertEqual([percent(x) for x in (0,0.1,0.731,1)],['0%','10%','73.1%','100%'])

    def test_all_findings_have_stable_register_entries_without_source_completion(self):
        folder=create_run(self.root,'accepted')
        assessment=json.loads((folder/'assessment.json').read_text());base=assessment['application_overview'][0]
        assessment['service_inventory']=[dict(base,claim='The application inventory includes an Invoice worker service owned by Finance and marked degraded.',value='Degraded'),
            dict(base,claim='An unparsed service description does not establish an owner.',value='opaque-service')]
        (folder/'assessment.json').write_text(json.dumps(assessment))
        data=load_run('accepted',self.root);output=generate('accepted',root=self.root)
        main=(output/'assessment.md').read_text();appendix=(output/'evidence-appendix.md').read_text()
        from reporting.artifacts import findings
        for row in findings(data['assessment']):
            self.assertEqual(appendix.count(f'id="finding-{row["id"]}"'),1)
            from reporting.render import md
            self.assertIn(md(row['finding']['claim']),appendix)
            self.assertIn(md(row['source_id']),appendix)
        self.assertIn('| Invoice worker | Finance | Not separately reported | degraded |',main)
        self.assertEqual(service_properties(findings(data['assessment'])[-1])[1:4],['Not separately reported']*3)
        with patch.object(Path,'read_text',side_effect=AssertionError('appendix read source')):
            self.assertEqual(evidence_appendix(data,output),appendix)

    def test_reference_sized_report_and_compact_comparison_categories(self):
        folder=create_run(self.root,'left');create_run(self.root,'right')
        assessment=json.loads((folder/'assessment.json').read_text());base=assessment['application_overview'][0]
        for section,count in [('service_inventory',6),('technology_identification',3),('operational_information',5),('security_relevant_observations',3)]:
            assessment[section]=[dict(base,attribute=f'property_{i}',claim=f'Reported property {i}.') for i in range(count)]
        (folder/'assessment.json').write_text(json.dumps(assessment))
        output=generate('left',root=self.root);lines=(output/'assessment.md').read_text().splitlines()
        self.assertGreaterEqual(len(lines),80);self.assertLessEqual(len(lines),150)
        comparison=compare('left','right',root=self.root).read_text()
        for category in ('Application identification','Technologies and versions','Infrastructure','Resources discovered','Authentication',
                         'Security observations','Unsupported conclusions','Important omissions','Token consumption','Execution time','Cost'):
            self.assertIn('| '+category+' |',comparison)


if __name__=='__main__':unittest.main()
