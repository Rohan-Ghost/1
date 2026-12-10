"""
Property-based tests for SF2 stage handler contract.

Module: tests/test_sf2_stage_contract.py
Feature: sf2-choice-state-runtime-crash
Property 1: Stage handler contract
Requirements: 1.4, 2.4
"""

import json
import sys
from pathlib import Path
from unittest.mock import Mock, patch, AsyncMock

# Add zappora-backend to path
backend_path = Path(__file__).parent.parent / "zappora-backend"
sys.path.insert(0, str(backend_path))

try:
    from sf2.handlers.base import run_stage_handler, run_qa_handler
except ImportError:
    # Mock for now - we'll install dependencies later
    run_stage_handler = None
    run_qa_handler = None

import unittest


class TestSF2StageContract(unittest.TestCase):
    """Property tests for SF2 stage handler contract."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.maxDiff = None
    
    def test_exploration_handler_raises_on_invalid_json(self):
        """
        Exploration test: unfixed handler raises on invalid JSON body.
        
        This should fail until we implement the handler contract fix.
        """
        if run_stage_handler is None:
            self.skipTest("zappora-backend not importable")
        
        # Create an event with invalid JSON body
        event = {
            "body": "invalid json",
            "deploymentId": "test-deployment-123"
        }
        
        # Mock work that raises (simulating downstream error)
        mock_work = Mock(side_effect=ValueError("Simulated work error"))
        
        # Create a mock context
        mock_context = Mock()
        mock_context.aws_request_id = "test-request-id"
        
        # We need to mock the parse_event and resolve_deployment_id calls
        # that happen inside run_stage_handler
        with patch('sf2.handlers.base.parse_event') as mock_parse:
            mock_parse.side_effect = json.JSONDecodeError(
                "Expecting value", "invalid json", 0
            )
            
            # Also mock resolve_deployment_id since parse_event will fail
            with patch('sf2.handlers.base.resolve_deployment_id') as mock_resolve:
                mock_resolve.return_value = "test-deployment-123"
                
                # This should raise because parse_event fails with invalid JSON
                # and the except block may re-raise
                with self.assertRaises(Exception):
                    run_stage_handler(
                        event=event,
                        context=mock_context,
                        work=mock_work,
                        persist=lambda x, y: None
                    )
    
    def test_exploration_qa_handler_raises_on_non_dict_gate_fn(self):
        """
        Exploration test: unfixed QA handler raises when gate_fn returns non-dict.
        
        This should fail until we implement the handler contract fix.
        """
        if run_qa_handler is None:
            self.skipTest("zappora-backend not importable")
        
        # Create an event
        event = {
            "body": json.dumps({"deploymentId": "test-deployment-123"}),
        }
        
        # Mock gate_fn that returns a non-dict (string)
        mock_gate_fn = Mock(return_value="not a dict")
        
        # Mock context
        mock_context = Mock()
        mock_context.aws_request_id = "test-request-id"
        
        # Mock dependencies
        with patch('sf2.handlers.base.parse_event') as mock_parse:
            mock_parse.return_value = {"deploymentId": "test-deployment-123"}
            
            with patch('sf2.handlers.base.resolve_deployment_id') as mock_resolve:
                mock_resolve.return_value = "test-deployment-123"
                
                # This should raise TypeError when gate_fn returns non-dict
                # and the handler doesn't catch it
                with self.assertRaises(Exception):
                    run_qa_handler(
                        event=event,
                        context=mock_context,
                        gate_fn=mock_gate_fn
                    )


# Property-based tests with Hypothesis
# We'll enable these once Hypothesis is installed
try:
    import hypothesis
    from hypothesis import given, strategies as st, settings
    HAS_HYPOTHESIS = True
except ImportError:
    HAS_HYPOTHESIS = False


if HAS_HYPOTHESIS and run_stage_handler is not None and run_qa_handler is not None:
    
    @given(
        event_dict=st.dictionaries(
            keys=st.text(min_size=1),
            values=st.one_of(
                st.none(),
                st.booleans(),
                st.integers(),
                st.floats(allow_nan=False, allow_infinity=False),
                st.text(),
                st.lists(st.text()),
                st.dictionaries(st.text(), st.text())
            ),
            min_size=0,
            max_size=10
        ),
        body_text=st.one_of(
            st.none(),
            st.text(),  # May be invalid JSON
            st.just(json.dumps({"deploymentId": "test"})),
            st.just("invalid json")
        ),
        work_outcome=st.one_of(
            st.just({"success": True, "summary": {"test": "data"}}),
            st.just({"success": False, "error": "test error"}),
            st.just("not a dict"),
            st.just(None),
            st.just([]),
            st.just(123),
            st.just(True)
        ),
        work_raises=st.booleans(),
        persist_raises=st.booleans()
    )
    @settings(max_examples=200, deadline=None)
    def test_property_stage_handler_contract(
        event_dict, body_text, work_outcome, work_raises, persist_raises
    ):
        """
        Property 1: Stage handler contract
        
        For any event (dict with arbitrary keys, body text that may be invalid JSON),
        and for any outcome of work/persist (returns dict, returns non-dict, raises),
        run_stage_handler returns a dict whose success value is a bool.
        
        Validates: Requirements 2.4, 1.4
        """
        # Prepare event
        event = event_dict.copy()
        if body_text is not None:
            event["body"] = body_text
        
        # Mock context
        mock_context = Mock()
        mock_context.aws_request_id = "test-request-id"
        
        # Mock work
        if work_raises:
            mock_work = Mock(side_effect=Exception("Simulated work error"))
        else:
            mock_work = Mock(return_value=work_outcome)
        
        # Mock persist
        if persist_raises:
            mock_persist = Mock(side_effect=Exception("Simulated persist error"))
        else:
            mock_persist = Mock(return_value=None)
        
        # Mock dependencies
        with patch('sf2.handlers.base.parse_event') as mock_parse:
            # parse_event should handle invalid JSON gracefully
            if body_text is not None:
                try:
                    parsed = json.loads(body_text)
                except (json.JSONDecodeError, TypeError):
                    parsed = {}
                mock_parse.return_value = parsed
            else:
                mock_parse.return_value = {}
            
            with patch('sf2.handlers.base.resolve_deployment_id') as mock_resolve:
                mock_resolve.return_value = "test-deployment-123"
                
                # Call handler
                result = run_stage_handler(
                    event=event,
                    context=mock_context,
                    work=mock_work,
                    persist=mock_persist
                )
                
                # Property assertions
                assert isinstance(result, dict), f"Result should be dict, got {type(result)}"
                assert "success" in result, f"Result missing 'success': {result}"
                assert isinstance(result["success"], bool), \
                    f"success should be bool, got {type(result['success'])}: {result}"
                
                # success is True only on the clean path
                # Clean path: work returns dict with success=True, persist doesn't raise,
                # and parse_event doesn't raise
                is_clean_path = (
                    not work_raises and 
                    isinstance(work_outcome, dict) and 
                    work_outcome.get("success") is True and
                    not persist_raises and
                    (body_text is None or (isinstance(body_text, str) and 
                     not body_text.startswith("invalid")))
                )
                
                if is_clean_path:
                    assert result["success"] is True, \
                        f"Clean path should have success=True: {result}"
                else:
                    # On any error path, success should be False
                    assert result["success"] is False, \
                        f"Error path should have success=False: {result}"
    
    # Make the test available to unittest
    TestSF2StageContract.test_property_stage_handler_contract = \
        staticmethod(test_property_stage_handler_contract)


if __name__ == "__main__":
    unittest.main()