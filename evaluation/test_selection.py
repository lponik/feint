import json
import unittest
from selection import MODEL, experiment, payload


class SelectionTest(unittest.TestCase):
    def run_case(self, actions):
        self.sent = []

        def respond(body):
            self.sent.append(body)
            item = actions.pop(0)
            return dict(model=MODEL,usage=dict(prompt_tokens=100,completion_tokens=10),
                        choices=[dict(finish_reason="stop",message=dict(content=json.dumps(item)))])
        return experiment(respond)

    def test_full(self):
        messages = payload()["messages"]
        keys = list(json.loads(messages[1]["content"]))
        report = self.run_case([{"read":k} for k in reversed(keys)] +
                               [{"claims":[{"key":"service_count","value":6}]}])
        self.assertEqual(self.sent[-1]["messages"],messages)
        self.assertEqual(report["metadata"]["input_tokens"],500)
        self.assertEqual(report["metadata"]["requests"],5)
        self.assertEqual(report["claim_counts"],{"correct":1})
        self.assertEqual(len(report["omitted_keys"]),41)

    def test_partial(self):
        report = self.run_case([{"read":"documentation"},{"finish":True},
                                {"claims":[{"key":"incident.root_cause","value":None}]}])
        self.assertEqual(len(report["unread"]),3)
        self.assertEqual(list(json.loads(self.sent[-1]["messages"][1]["content"])),["documentation"])

    def test_invalid(self):
        for actions in [[{"read":"unknown"}],[{"read":"documentation"}]*2]:
            with self.assertRaises(ValueError):
                self.run_case(actions)
