"""Tests for SF2 Bedrock Agent swarm."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from sf2.agents.domain_experts import expert_for_project, resolve_vertical
from sf2.agents.registry import AGENTS, agents_enabled
from sf2.agents.swarm import run_production_swarm


class TestDomainExperts(unittest.TestCase):
    def test_gym_resolves_to_fitness(self):
        self.assertEqual(resolve_vertical({"businessCategory": "Gym"}), "Fitness")

    def test_expert_has_role_features(self):
        expert = expert_for_project({"appName": "PowerGym", "businessCategory": "Fitness"})
        self.assertEqual(expert["vertical"], "Fitness")
        self.assertIn("admin_features", expert)
        self.assertIn("trainer_features", expert)
        self.assertIn("customer_features", expert)

    def test_beauty_expert(self):
        expert = expert_for_project({"businessCategory": "Beauty & Wellness"})
        self.assertIn("Salon", expert["expert_title"])


class TestAgentRegistry(unittest.TestCase):
    def test_all_agents_defined(self):
        self.assertEqual(set(AGENTS.keys()), {"supervisor", "frontend", "backend", "quality", "devops", "security"})

    def test_agents_enabled_default(self):
        os.environ.pop("SF2_BEDROCK_AGENTS_ENABLED", None)
        self.assertTrue(agents_enabled())


class TestAgentSwarmOffline(unittest.TestCase):
    def test_plan_phase_offline(self):
        os.environ["SF2_BEDROCK_ENABLED"] = "false"
        project = {"appName": "TestGym", "businessCategory": "Fitness", "prompt": "gym app", "projectId": "p1"}
        plan = {"planId": "growth", "features": ["auth", "booking", "payments"]}
        result = run_production_swarm(project, plan, phase="plan")
        self.assertTrue(result.get("success", True))
        self.assertIn("supervisor", result)
        self.assertEqual(result["supervisor"]["expert"]["vertical"], "Fitness")


if __name__ == "__main__":
    unittest.main()
