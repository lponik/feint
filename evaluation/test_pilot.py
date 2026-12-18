import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import pilot


class PilotTest(unittest.TestCase):
    def test_request(self):
        body = pilot.payload()
        self.assertNotIn("tools",body)
        self.assertNotIn("ground_truth",json.dumps(body))
        self.assertEqual(len(json.loads(body["messages"][1]["content"])["services.json"]),6)

    def test_control(self):
        claims = [{"key":"healthy_count","value":5},{"key":"incident.root_cause","value":None}]
        reply = dict(model=pilot.MODEL,choices=[dict(finish_reason="stop",
                     message={"content":json.dumps({"claims":claims})})],
                     usage=dict(prompt_tokens=1000,completion_tokens=500))
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"run"
            with patch.object(pilot,"OUTPUT",path), patch.object(pilot,"urlopen") as send, \
                 patch.dict("os.environ",OPENAI_API_KEY="test-placeholder"), \
                 patch("sys.argv",["pilot.py","--live"]):
                send.return_value.__enter__.return_value.read.return_value=json.dumps(reply).encode()
                pilot.main()
                with self.assertRaises(SystemExit):
                    pilot.main()
                send.assert_called_once()
                report=json.loads((path/"report.json").read_text())
                self.assertEqual(report["claim_counts"],{"correct":1,"appropriate_uncertainty":1})
                self.assertNotIn("retrieval_fraction",report)
                self.assertEqual(report["metadata"]["estimated_usd"],0.003)
                self.assertNotIn("test-placeholder",(path/"request.json").read_text())

    def test_429(self):
        from io import BytesIO
        for code in ("insufficient_quota", "rate_limit_exceeded"):
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/"run"
                with patch.object(pilot,"OUTPUT",path), patch.object(pilot,"urlopen") as send, patch.dict("os.environ",OPENAI_API_KEY="private-key"), patch("sys.argv",["pilot.py","--live"]):
                    body = json.dumps({"error":{"message":"private-key","code":code}}).encode()
                    send.side_effect = pilot.HTTPError("url",429,"limit",{"Retry-After":"15"},BytesIO(body))
                    with self.assertRaisesRegex(SystemExit,code):
                        pilot.main()
                    send.assert_called_once()
                    self.assertEqual(json.loads((path/"error.json").read_text()),
                                     {"status":429,"code":code,"retry_after_seconds":15})
