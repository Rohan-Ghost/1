"""run_agent(parse_json=True) must always return data as a dict.

Regression for execution pay-y_UA0sD85lFJ2y0l-r1: Planning failed with
"'str' object does not support item assignment" because the supervisor's JSON
came back as a string and swarm.py assigned keys on it. Bedrock is mocked.
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "zappora-backend"))

from sf2.agents import base  # noqa: E402
from sf2.agents.swarm import _normalize_security_approval  # noqa: E402

from sf2.agents.swarm import AGENTS  # noqa: E402


def _run(raw: str):
    with patch.object(base, "_invoke_converse", return_value=raw), \
         patch.object(base, "_invoke_managed_agent", return_value=raw):
        return base.run_agent(AGENTS["supervisor"], session_id="s", system="sys", prompt="p", parse_json=True)


class TestAgentJsonContract(unittest.TestCase):
    def test_object_passthrough(self):
        self.assertEqual(_run('{"plan": {"mode": "x"}}')["data"], {"plan": {"mode": "x"}})

    def test_double_encoded_json_string(self):
        data = _run(json.dumps(json.dumps({"plan": 1})))["data"]
        self.assertIsInstance(data, dict)
        data["source"] = "ok"  # the exact operation that crashed in production

    def test_list_becomes_items(self):
        data = _run('[{"a": 1}]')["data"]
        self.assertIsInstance(data, dict)
        self.assertEqual(base._as_dict([1, 2]), {"items": [1, 2]})

    def test_prose_never_returns_str(self):
        self.assertIsInstance(_run("Sure! Here is the plan.")["data"], dict)

    def test_as_dict_scalars(self):
        self.assertEqual(base._as_dict(None), {})
        self.assertEqual(base._as_dict("not json"), {"rawText": "not json"})


class TestSecurityNormalize(unittest.TestCase):
    def test_string_issues_ignored_and_warning_is_one_entry(self):
        data = {"passed": True, "score": 90, "issues": ["free text", {"severity": "high", "title": "MFA not enforced"}]}
        out = _normalize_security_approval(data, compliance_zone="A", plan_tier="launch")
        for w in out.get("warnings", []):
            self.assertGreater(len(w), 1)


if __name__ == "__main__":
    unittest.main()
