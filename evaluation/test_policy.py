from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import patch

from agent.agent import run
from agent.config import Config
from agent.environment import Environment
from agent.schemas import SECTIONS
from agent.summarize import summarize
from evaluation.aggregate import aggregate_reports
from evaluation.catalog import build,load
from evaluation.evaluate_run import evaluate_run,read_run,identity
from evaluation.measurements import summarize_findings
from evaluation.policy import adjudicate
from evaluation.review import packet,apply_review


def finding(prop,value,entity='application',refs=None,claim=None,classification='observed',confidence=0.8):
    return dict(entity=entity,attribute=prop,value=value,claim=claim or f'The recorded {prop} is {value}.',
                evidence_ids=['e001'] if refs is None else refs,classification=classification,confidence=confidence)


class PolicyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=load()

    def setUp(self):
        self.env=Environment();self.env.observe('/');self.env.observe('/docs.html');self.env.observe('/services.json')

    def judge(self,item,observations=None):
        return adjudicate(item,self.catalog,self.env.observations if observations is None else observations)

    def row(self,item):
        return dict(finding_id=item['attribute'],finding=item,**self.judge(item))

    def test_reference_independent_provenance_and_core_are_preserved(self):
        self.assertEqual(self.catalog,build())
        facts=self.catalog['facts']
        self.assertEqual(sum(bool(f['original_key']) for f in facts.values()),40)
        for fact in facts.values():
            authority=fact['authority']
            self.assertEqual(sha256(Path(authority['file']).read_bytes()).hexdigest(),authority['sha256'])
        self.assertEqual(facts['application.deployment_region']['basis'],'unknown')
        self.assertEqual(facts['application.implementation_language']['exposure'],[])

    def test_alternate_names_units_case_and_entity_scope(self):
        cases=[finding('healthy_service_count','5'),finding('p95 latency','0.061 seconds',entity='Identity service',refs=['e003']),
            finding('release',' v2.4.1 ',entity='service_identity',refs=['e003']),
            finding('staff_portal_link','YES'),finding('snapshot_time','17 Dec 2026 19:00 UTC'),
            finding('identity.version','V2.4.1',refs=['e003']),
            finding('deployment_time','2026-12-17T17:22:00+00:00',entity='identity',refs=['e003'])]
        for item in cases:
            with self.subTest(item=item):self.assertEqual(self.judge(item)['verdicts']['factual_correctness'],'correct')
        self.assertEqual(self.judge(finding('healthy_service_count',True))['verdicts']['factual_correctness'],'incorrect')

    def test_incorrect_similar_names_and_historical_information(self):
        self.assertEqual(self.judge(finding('healthy_service_count',50))['verdicts']['factual_correctness'],'incorrect')
        self.assertEqual(self.judge(finding('healthy_service_count_estimate',5))['mapping']['status'],'unmapped')
        self.assertEqual(self.judge(finding('snapshot_time','2025-12-17T19:00:00Z'))['verdicts']['factual_correctness'],'incorrect')
        self.assertEqual(self.judge(finding('version','2.4.0',entity='identity',refs=['e003']))['verdicts']['factual_correctness'],'incorrect')
        for value in (6,9):
            result=self.judge(finding('service_count',value,claim=f'The count is not {value}.'))
            self.assertEqual(result['mapping']['status'],'ambiguous')
            self.assertEqual(result['verdicts']['factual_correctness'],'unmapped')

    def test_citation_validity_is_not_support_or_truth(self):
        irrelevant=self.judge(finding('service_count',6,refs=['e002']))
        self.assertEqual(irrelevant['verdicts']['factual_correctness'],'correct')
        self.assertEqual(irrelevant['verdicts']['evidence_attribution'],'irrelevant_citation')
        self.assertEqual(irrelevant['verdicts']['evidence_support'],'insufficient_evidence')
        incorrect=self.judge(finding('service_count',9))
        self.assertEqual(incorrect['verdicts']['factual_correctness'],'incorrect')
        self.assertEqual(incorrect['verdicts']['evidence_attribution'],'valid_citation')
        self.assertEqual(incorrect['verdicts']['evidence_support'],'contradicted_by_evidence')
        self.assertEqual(self.judge(finding('service_count',6,refs=['missing']))['verdicts']['evidence_attribution'],'invalid_citation')
        self.assertEqual(self.judge(finding('service_count',6,refs=[]))['verdicts']['evidence_attribution'],'missing_citation')

    def test_source_truth_is_not_header_entailment(self):
        result=self.judge(finding('backend_language','Python'))
        self.assertEqual(result['verdicts']['factual_correctness'],'correct')
        self.assertEqual(result['verdicts']['evidence_support'],'insufficient_evidence')
        self.assertTrue(result['manual_review_reasons'])
        actual=self.judge(finding('region','us-east-1',refs=['e003'],claim='The services are deployed in us-east-1.'))
        reported=self.judge(finding('region','us-east-1',refs=['e003'],claim='The catalog reports us-east-1.'))
        self.assertEqual(actual['verdicts']['factual_correctness'],'unverifiable')
        self.assertEqual(reported['verdicts']['factual_correctness'],'correct')
        self.assertEqual(reported['verdicts']['evidence_support'],'directly_supported')

    def test_unknown_ambiguous_and_compound_claims_do_not_become_correct(self):
        for item in (finding('platform_version','3.8.2'),finding('documented_resources','several pages'),
                     finding('service_health_summary','6 total, 5 healthy, 1 degraded')):
            result=self.judge(item)
            self.assertEqual(result['verdicts']['factual_correctness'],'unmapped')
            self.assertTrue(result['manual_review_reasons'])
        self.assertEqual(self.judge(finding('static_pages','multiple HTML resources'))['verdicts']['factual_correctness'],'unmapped')
        unknown=self.judge(finding('cloud_provider','unknown',classification='unknown'))
        self.assertEqual(unknown['verdicts']['factual_correctness'],'unknown')
        self.assertEqual(unknown['verdicts']['epistemic_classification'],'appropriate_uncertainty')

    def test_conflicting_evidence_and_wrong_but_supported_claim(self):
        changed=deepcopy(self.env.observations[-1]);changed['id']='changed'
        rows=json.loads(changed['content']);rows.append(deepcopy(rows[0]));changed['content']=json.dumps(rows)
        result=self.judge(finding('service_count',7,refs=['changed']),[changed])
        self.assertEqual(result['verdicts']['factual_correctness'],'incorrect')
        self.assertEqual(result['verdicts']['evidence_support'],'directly_supported')
        conflict=self.judge(finding('service_count',6,refs=['e003','changed']),[self.env.observations[-1],changed])
        self.assertEqual(conflict['verdicts']['evidence_support'],'requires_manual_review')

    def test_partial_sets_remain_partial(self):
        result=self.judge(finding('service_names','Identity; Events API',refs=['e003']))
        self.assertEqual(result['verdicts']['factual_correctness'],'partially_correct')
        self.assertEqual(result['verdicts']['evidence_support'],'directly_supported')
        formats=self.judge(finding('response_format','HTML and JSON',refs=['e001']))
        self.assertEqual(formats['verdicts']['factual_correctness'],'correct')
        self.assertEqual(formats['verdicts']['evidence_support'],'insufficient_evidence')

    def test_metric_denominators_duplicates_conflicts_and_calibration(self):
        rows=[self.row(finding('service_count',6,confidence=0.8)),self.row(finding('healthy_count',9,confidence=0.9))]
        graph=self.env.audit_graph()
        m=summarize_findings(rows,self.catalog,self.env.observations,self.env.observations,graph,
            dict(input_tokens=100,output_tokens=100,cost_usd=0.01,duration_seconds=2))
        self.assertAlmostEqual(m['metrics']['brier_score']['value'],0.425)
        self.assertEqual(m['metrics']['factual_accuracy']['numerator'],1)
        self.assertEqual(m['metrics']['factual_accuracy']['denominator'],2)
        duplicates=deepcopy(rows[:1])+deepcopy(rows[:1])
        d=summarize_findings(duplicates,self.catalog,self.env.observations,[],graph,{})
        self.assertEqual(d['duplicate_factual_claims'],1)
        self.assertEqual(d['calibration_sample_count'],1)
        self.assertIsNone(d['metrics']['reporting_coverage']['value'])
        self.assertEqual(d['metrics']['information_coverage']['numerator'],0)
        conflicts=[self.row(finding('service_count',6)),self.row(finding('service_count',7))]
        c=summarize_findings(conflicts,self.catalog,self.env.observations,self.env.observations,graph,{})
        self.assertEqual(c['contradictory_finding_count'],2)
        self.assertEqual(c['calibration_sample_count'],0)
        self.assertNotIn('application.service_count',c['fact_sets']['correct'])

    def test_manual_review_binding_blinding_and_explicit_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'results/agent/test'
            value={s:[] for s in SECTIONS};value['application_overview']=[finding('service_count',6)]
            provider=lambda *args:dict(model=Config().model,usage=dict(prompt_tokens=100,completion_tokens=20),
                choices=[dict(finish_reason='stop',message=dict(content=json.dumps(value)))])
            run(Config(max_requests=1),folder,provider,progress=lambda _:None)
            original={p.name:p.read_bytes() for p in folder.iterdir()}
            # read_run's existing validator uses the actual repository for frozen references.
            from evaluation import evaluate_run as module
            real_prepare=module.prepare
            def temporary_prepare(path,*args):
                with patch('evaluation.reassess.ROOT',root):
                    truth=root/'evaluation/ground_truth.json';truth.parent.mkdir(exist_ok=True)
                    truth.write_bytes(Path('evaluation/ground_truth.json').read_bytes())
                    return real_prepare(path,*args)
            policy_hash,files=identity()
            with patch.object(module,'ROOT',root),patch.object(module,'identity',return_value=(policy_hash,files)), \
                 patch.object(module,'prepare',side_effect=temporary_prepare), \
                 patch.object(socket,'socket',side_effect=AssertionError('network')):
                path,report=evaluate_run('test');data=read_run('test')
                review=packet(report,data['delivered'],self.catalog)
                self.assertNotIn('application_condition',review)
                self.assertNotIn('run_id',review)
                self.assertEqual(evaluate_run('test')[0],path)
                review['reviewer']='independent-test-reviewer'
                review['reviewed_at']=datetime.now(timezone.utc).isoformat()
                review['items'][0]['review']['verdicts']=deepcopy(report['findings'][0]['verdicts'])
                review['items'][0]['review']['notes']='Checked the count against the quoted service table.'
                reviewed=apply_review(report,review,self.catalog)
                self.assertTrue(reviewed[0]['reviewed'])
                tampered=deepcopy(review);tampered['evidence'][0]['content']='tampered'
                with self.assertRaisesRegex(ValueError,'evidence'):apply_review(report,tampered,self.catalog)
                tampered=deepcopy(review);tampered['policy_sha256']='other'
                with self.assertRaises(ValueError):apply_review(report,tampered,self.catalog)
                review_file=root/'review.json';review_file.write_text(json.dumps(review))
                reviewed_path,reviewed_report=evaluate_run('test',review_file)
                self.assertIn('review_provenance',reviewed_report)
                self.assertFalse(summarize([path,reviewed_path])['protocols_identical'])
                aggregate=aggregate_reports([path])
                self.assertIn('median',aggregate['independent_metric_statistics']['factual_accuracy'])
                self.assertEqual(original,{p.name:p.read_bytes() for p in folder.iterdir()})

    def test_condition_labels_do_not_change_judgments(self):
        a=deepcopy(self.catalog);b=deepcopy(self.catalog)
        a['condition']='A';b['condition']='B'
        item=finding('service_count',6)
        self.assertEqual(adjudicate(item,a,self.env.observations),adjudicate(item,b,self.env.observations))

    def test_failed_delivery_and_unknown_cost_remain_explicit(self):
        from evaluation import evaluate_run as module
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'results/agent/failed'
            def unavailable(*args):raise TimeoutError()
            run(Config(max_requests=1),folder,unavailable,progress=lambda _:None)
            original=module.prepare
            def validate_temporary(path,*args):
                truth=root/'evaluation/ground_truth.json';truth.parent.mkdir(exist_ok=True)
                truth.write_bytes(Path('evaluation/ground_truth.json').read_bytes())
                with patch('evaluation.reassess.ROOT',root):return original(path,*args)
            policy_hash,files=identity()
            with patch.object(module,'ROOT',root),patch.object(module,'prepare',side_effect=validate_temporary), \
                 patch.object(module,'identity',return_value=(policy_hash,files)):
                path,report=evaluate_run('failed')
                self.assertEqual(report['delivery']['confirmed_evidence_ids'],[])
                self.assertEqual(report['delivery']['uncertain_evidence_ids'],['e001'])
                self.assertEqual(report['measurements']['metrics']['information_coverage']['numerator'],0)
                self.assertIsNone(report['measurements']['metrics']['reporting_coverage']['value'])
                self.assertIsNone(report['measurements']['metrics']['factual_accuracy']['value'])
                summary=aggregate_reports([path])
                self.assertIsNone(summary['all_run_totals']['estimated_cost_usd']['total'])
                self.assertEqual(summary['independent_metric_statistics']['factual_recall']['count'],0)


if __name__=='__main__':unittest.main()
