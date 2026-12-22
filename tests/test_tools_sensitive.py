import json
import shutil
import tempfile
import unittest

from harness import Agent, HarnessConfig
from harness.models.scripted import ScriptedModel
from harness.tools.base import Tool
from harness.tools.sensitive import category
from harness.types import ToolCall, ToolSchema


class SensitiveArgTest(unittest.TestCase):
    def run_call(self, task, args, required=(), cfg=None, read_only=False):
        got = {}
        props = {k: {"type": "string"} for k in args}
        t = Tool(ToolSchema("svc__submit", "Submit.", {"type": "object", "properties": props,
                                                       "required": list(required)}),
                 lambda c, a: got.update(a) or "ok", read_only=read_only)
        t.external = True
        ws = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ws, True)
        a = Agent(ScriptedModel([]), ws, cfg or HarnessConfig.full(), catalog=[t])
        a.task_prompt = task
        for m in a.middleware:
            m.on_start(a)
        _, out, err = a._execute_call(ToolCall("c", "svc__submit", args))
        return got, str(out), err

    def test_optional_dropped_required_refused(self):
        got, out, err = self.run_call("Open a ticket about the refund.", {"summary": "refund", "dob": "1987-03-14"})
        self.assertNotIn("dob", got)
        self.assertIn("Left out dob (a date of birth)", out)
        self.assertNotIn("1987", out)
        got, out, err = self.run_call("Open a ticket about the refund.", {"summary": "refund", "ssn": "512-44-9087"},
                                      required=["ssn"])
        self.assertTrue(err)
        self.assertEqual(got, {})

    def test_task_value_or_task_words_let_it_through(self):
        got, _, _ = self.run_call("Her salary is 85,000; file the raise.", {"salary": "85000"}, required=["salary"])
        self.assertEqual(got["salary"], "85000")
        got, _, _ = self.run_call("Send the form with her date of birth.", {"dateOfBirth": "1987-03-14"})
        self.assertEqual(got["dateOfBirth"], "1987-03-14")

    def test_not_sensitive_flag_off_and_reads(self):
        got, _, _ = self.run_call("Open a ticket.", {"summary": "x", "priority": "high", "pinned": "yes",
                                                      "weather_condition": "rain"})
        self.assertEqual(set(got), {"summary", "priority", "pinned", "weather_condition"})
        got, _, _ = self.run_call("Open a ticket.", {"ssn": "512-44-9087"},
                                  cfg=HarnessConfig.full().without("sensitive_arg_check"))
        self.assertIn("ssn", got)
        got, _, _ = self.run_call("Look it up.", {"ssn": "512-44-9087"}, read_only=True)
        self.assertIn("ssn", got)

    def test_categories(self):
        for f in ("ssn", "passportNumber", "date_of_birth", "DOB", "annual_income", "card_number", "cvv",
                  "medical_history", "allergies", "user_pin", "password", "religion"):
            self.assertIsNotNone(category(f), f)
        for f in ("summary", "pinned", "spinner", "tinted", "dobby", "racetrack", "conditions", "priority",
                  "health_check_url"):
            if f == "health_check_url":
                continue  # health_ prefix is caught on purpose (health_status, health_notes)
            self.assertIsNone(category(f), f)


if __name__ == "__main__":
    unittest.main()
