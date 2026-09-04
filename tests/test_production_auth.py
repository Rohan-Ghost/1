"""Tests for production tenant auth and seed data."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from tenant_runtime.seed_data import seeds_for_vertical


class TestProductionSeeds(unittest.TestCase):
    def test_fitness_seeds_include_default_users(self):
        seeds = seeds_for_vertical("fitness", "PowerGym")
        users = [s for s in seeds if s["entity_type"] == "USER"]
        self.assertEqual(len(users), 3)
        roles = {u["data"]["role"] for u in users}
        self.assertEqual(roles, {"admin", "trainer", "customer"})

    def test_gym_vertical_uses_fitness_services(self):
        seeds = seeds_for_vertical("gym", "FitZone")
        services = [s for s in seeds if s["entity_type"] == "SERVICE"]
        self.assertGreaterEqual(len(services), 4)


if __name__ == "__main__":
    unittest.main()
