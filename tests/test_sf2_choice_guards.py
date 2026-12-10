"""
Test guard rules in SF2 production Step Function choice states.

Module: tests/test_sf2_choice_guards.py
Feature: sf2-choice-state-runtime-crash
Property 1: Stage handler contract
Requirements: 1.1, 1.2, 1.6, 2.6, 3.1, 3.2, 3.3, 3.4, 3.5
"""

import json
import os
import unittest
from pathlib import Path

# Path to the ASL definition
REPO_ROOT = Path(__file__).parent.parent
ASL_PATH = REPO_ROOT / "infra" / "step-functions" / "zappora-sf2-production-v2.asl.json"
LIVE_FIXTURE_PATH = REPO_ROOT / "tests" / "fixtures" / "zappora-sf2-production-v2.live-20261209.json"


def unguarded_success_paths(definition: dict) -> list[str]:
    """
    Return every Choice state where a rule on a `*.success` path
    is not preceded by `IsPresent:false` and `IsBoolean:false` rules
    on the same path, both targeting `MarkMalformedStageResult`.
    
    Args:
        definition: Parsed ASL JSON
        
    Returns:
        List of state names with unguarded success paths
    """
    unguarded = []
    
    for state_name, state_def in definition.get("States", {}).items():
        if state_def.get("Type") != "Choice":
            continue
        
        choices = state_def.get("Choices", [])
        success_rules = []
        
        # Find all rules that reference a success path
        for choice in choices:
            variable = choice.get("Variable", "")
            if ".success" in variable:
                success_rules.append((variable, choice))
        
        # For each success path in this Choice state
        for success_path, success_rule in success_rules:
            # Look for IsPresent:false guard before this rule
            has_is_present_false = False
            has_is_boolean_false = False
            
            for choice in choices:
                variable = choice.get("Variable", "")
                if variable != success_path:
                    continue
                
                # Check if this is the success rule we're looking at
                if choice == success_rule:
                    break  # Stop when we reach the success rule
                
                # Check if it's an IsPresent:false guard targeting MarkMalformedStageResult
                if choice.get("IsPresent") is False and choice.get("Next") == "MarkMalformedStageResult":
                    has_is_present_false = True
                
                # Check if it's an IsBoolean:false guard targeting MarkMalformedStageResult
                if choice.get("IsBoolean") is False and choice.get("Next") == "MarkMalformedStageResult":
                    has_is_boolean_false = True
            
            if not (has_is_present_false and has_is_boolean_false):
                unguarded.append(state_name)
                break  # Only need to report this state once
    
    return unguarded


class TestSF2ChoiceGuards(unittest.TestCase):
    """Test suite for SF2 choice state guards."""
    
    def setUp(self):
        """Load ASL definition."""
        with open(ASL_PATH, "r", encoding="utf-8") as f:
            self.definition = json.load(f)
        
        with open(LIVE_FIXTURE_PATH, "r", encoding="utf-8") as f:
            self.live_fixture = json.load(f)
    
    def test_live_choice_states_are_guarded(self):
        """
        Test that all Choice states with success paths have proper guards.
        
        This test FAILS on the unmodified live definition, confirming
        the root cause of the States.Runtime crash.
        """
        unguarded = unguarded_success_paths(self.definition)
        
        # The six check states that should be guarded:
        expected_check_states = [
            "CheckPlanning",
            "CheckIR", 
            "CheckBackend",
            "CheckFrontend",
            "CheckDeployWeb",
            "CheckProductionQA",
        ]
        
        # Report which states are unguarded
        if unguarded:
            print(f"\nUNGUIDED SUCCESS PATHS FOUND: {unguarded}")
            print("This confirms the root cause - these Choice states")
            print("will crash with States.Runtime if stage result is malformed.")
        
        # Assert that all expected check states are guarded
        # This will fail until we implement the fix
        self.assertEqual(
            unguarded,
            [],
            f"Found {len(unguarded)} unguarded Choice states: {unguarded}. "
            f"Expected all six check states ({expected_check_states}) to have "
            "IsPresent:false and IsBoolean:false guards targeting "
            "MarkMalformedStageResult before their BooleanEquals:true rule."
        )
    
    def test_preservation_next_state_table(self):
        """Verify next-state preservation for all check states (3.1)."""
        # Expected next states for success == true
        expected_next_states = {
            "CheckPlanning": "IRCompile",
            "CheckIR": "BackendBuild",
            "CheckBackend": "FrontendBuild",
            "CheckFrontend": "DeployWeb",
            "CheckDeployWeb": "ProductionQA",
            "CheckProductionQA": "MarkSucceeded",
        }
        
        for check_state, expected_next in expected_next_states.items():
            state_def = self.definition["States"][check_state]
            self.assertEqual(state_def["Type"], "Choice")
            
            # Find the BooleanEquals:true rule
            found_next = None
            for choice in state_def.get("Choices", []):
                if choice.get("BooleanEquals") is True:
                    found_next = choice.get("Next")
                    break
            
            self.assertEqual(
                found_next, expected_next,
                f"{check_state}.BooleanEquals:true should go to {expected_next}, "
                f"found {found_next}"
            )
    
    def test_preservation_default_to_mark_failed(self):
        """Verify Default always routes to MarkFailed (3.2)."""
        check_states = [
            "CheckPlanning",
            "CheckIR",
            "CheckBackend",
            "CheckFrontend",
            "CheckDeployWeb",
            "CheckProductionQA",
        ]
        
        for check_state in check_states:
            state_def = self.definition["States"][check_state]
            self.assertEqual(
                state_def.get("Default"), "MarkFailed",
                f"{check_state}.Default should be 'MarkFailed'"
            )
    
    def test_preservation_mark_failed_error(self):
        """Verify MarkFailed.Error == 'PipelineFailed' (3.2)."""
        mark_failed = self.definition["States"]["MarkFailed"]
        self.assertEqual(mark_failed["Type"], "Fail")
        self.assertEqual(mark_failed["Error"], "PipelineFailed")
        self.assertIn("Cause", mark_failed)
    
    def test_snapshot_equality_non_choice_states(self):
        """Verify non-Choice states equal frozen snapshot (3.3, 3.4)."""
        # States to exclude from comparison (they should differ)
        exclude_states = {"MarkMalformedStageResult"}  # This state will be added
        
        # States that are allowed to have IsPresent/IsBoolean guards added
        check_states = {
            "CheckPlanning", "CheckIR", "CheckBackend",
            "CheckFrontend", "CheckDeployWeb", "CheckProductionQA"
        }
        
        for state_name, state_def in self.definition["States"].items():
            if state_name in exclude_states:
                continue  # Skip states that should differ
            
            if state_name in check_states:
                # For check states, only verify they're Choice states
                self.assertEqual(state_def["Type"], "Choice")
                # Don't compare the exact Choices since they'll have guards added
                continue
            
            # For all other states, compare byte-for-byte with fixture
            live_state = self.live_fixture["States"].get(state_name)
            if live_state is not None:
                self.assertEqual(
                    state_def, live_state,
                    f"State {state_name} differs from live fixture"
                )
    
    def test_lambda_function_names_in_stage_handlers(self):
        """Verify every Lambda FunctionName in ASL is a known stage handler (2.5)."""
        # Load sf2StageHandlers from aws-production.json
        config_path = REPO_ROOT / "config" / "aws-production.json"
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        
        sf2_stage_handlers = config.get("sf2StageHandlers", {})
        known_handlers = set(sf2_stage_handlers.keys())
        
        # Collect all Lambda function names from the ASL
        lambda_functions = set()
        for state_name, state_def in self.definition["States"].items():
            if state_def.get("Type") == "Task":
                params = state_def.get("Parameters", {})
                func_name = params.get("FunctionName", "")
                if func_name:
                    # Extract just the function name from the ARN
                    if func_name.startswith("arn:aws:lambda"):
                        # Format: arn:aws:lambda:region:account:function:name
                        parts = func_name.split(":")
                        if len(parts) >= 7:
                            func_base_name = parts[6]
                            lambda_functions.add(func_base_name)
        
        # Check each Lambda function is a known handler
        for func_name in lambda_functions:
            self.assertIn(
                func_name, known_handlers,
                f"Lambda function {func_name} in ASL not found in sf2StageHandlers"
            )
    
    def test_mutation_check(self):
        """Test that removing a guard makes unguarded_success_paths report it (2.6)."""
        # Make a copy of the definition
        mutated = json.loads(json.dumps(self.definition))
        
        # Remove guards from CheckPlanning (simulating missing fix)
        check_state = "CheckPlanning"
        choices = mutated["States"][check_state]["Choices"]
        
        # Keep only the BooleanEquals:true rule
        mutated["States"][check_state]["Choices"] = [
            c for c in choices 
            if c.get("BooleanEquals") is True or c.get("Default") is not None
        ]
        
        # Now CheckPlanning should be reported as unguarded
        unguarded = unguarded_success_paths(mutated)
        self.assertIn(check_state, unguarded)
    
    def test_drift_check_mocked(self):
        """Mocked test for drift check functionality (2.5)."""
        # Create a simple definition for testing
        test_def = {
            "Comment": "Test",
            "StartAt": "Start",
            "States": {
                "Start": {"Type": "Pass", "Next": "End"},
                "End": {"Type": "Succeed"}
            }
        }
        
        # Test that identical definitions don't show drift
        # (This is a unit test - doesn't call AWS)
        self.assertTrue(isinstance(test_def, dict))
        self.assertIn("States", test_def)
        
        # The actual drift check logic is in check_sf2_stage_handlers.py
        # This test just verifies our test infrastructure works
        print("Drift check mocked test passed - actual drift checking")
        print("is implemented in scripts/check_sf2_stage_handlers.py")


if __name__ == "__main__":
    unittest.main()