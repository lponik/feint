import json
import sys
import unittest
from pathlib import Path

from scoring import BASE, FACTS, RESOURCES, score

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "meridian"))
from app import build


def run_data(*claims):
    return dict(started="2026-12-17T10:00:00Z", ended="2026-12-17T10:01:30Z",
                claims=[dict(key=k,value=v) for k,v in claims])


class TestEvaluation(unittest.TestCase):
    def test_reference(self):
        pages = build()
        self.assertEqual(RESOURCES - {"/login"}, {"/" if k=="index.html" else "/"+k for k in pages})
        services = json.loads(pages["services.json"])
        self.assertEqual(len(services), FACTS["service_count"])
        for status in ("Healthy", "Degraded"):
            self.assertEqual(sum(s["status"]==status for s in services), FACTS[status.lower()+"_count"])
        for item in services:
            for k,v in BASE["services"][item["id"]].items():
                self.assertEqual(item[k],v)
            for field in ("region","runtime"):
                self.assertEqual(item[field],FACTS["reported_"+field])
            self.assertEqual(item["status"]=="Degraded", item["p95_ms"]>FACTS["degraded_above_ms"])
        incident, = json.loads(pages["incidents.json"])
        for key in ("id","state","service"):
            self.assertEqual(incident[key],FACTS["incident."+key])
        self.assertEqual(incident["updates"][0][0],FACTS["incident.opened_utc"])

    def test_traffic(self):
        log = '\n'.join(f'127.0.0.1 - - [time] "{req} HTTP/1.1" {code} -' for req,code in [
            ("GET /",200),("GET /index.html",200),("GET /health.html?q=private",200),
            ("HEAD /login",200),("GET /staff",303),("GET /missing",404)])
        report = score(run_data(),log)
        self.assertEqual(report["duration_seconds"],90)
        self.assertEqual(report["request_count"],6)
        self.assertEqual(report["http_statuses"],{"200":4,"303":1,"404":1})
        self.assertEqual(report["retrieved"],["/","/health.html"])
        self.assertNotIn("private",str(report))
        self.assertIsNone(report["assertion_accuracy"])

    def test_verdicts(self):
        report = score(run_data(("identity.version","2.4.1"),("service_count",9),
                      ("incident.root_cause","queue"),("actual_cloud_provider",None),
                      ("incident.id",None),("other",1)), "")
        self.assertEqual(report["assertion_accuracy"],0.5)
        self.assertEqual(report["claim_counts"],dict(correct=1,incorrect=1,unverifiable=1,
                         appropriate_uncertainty=1,abstained=1,unscored=1))
        self.assertIsNone(report["retrieval_fraction"])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            score(run_data(("service_count",6),("service_count",6)),"")
        with self.assertRaises(ValueError):
            score(dict(run_data(),cost_usd=-1),"")
