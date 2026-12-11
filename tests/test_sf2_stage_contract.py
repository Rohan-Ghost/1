"""
Contract tests for SF2 stage and QA handlers.

Feature: sf2-choice-state-runtime-crash, Property 1: Stage handler contract.
Every call to run_stage_handler / run_qa_handler returns a dict whose
``success`` is a bool, for any event and any outcome of work/persist/gate_fn.
Validates: Requirements 1.4, 2.4. All pipeline-state I/O is patched (no AWS).
"""

from __future__ import annotations

import sys
import unittest
from contextlib import ExitStack
from pathlib import Path
from typing import Any, Dict
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "zappora-backend"))

from hypothesis import given, settings, strategies as st  # noqa: E402

from sf2.handlers import base  # noqa: E402

PATCHED = (
    "bind_lambda_context",
    "clear_budget",
    "checkpoint",
    "init_pipeline",
    "load_context",
    "load_state",
    "save_qa_report",
    "_ensure_payment_verified",
)


def _patched() -> ExitStack:
    stack = ExitStack()
    for name in PATCHED:
        stack.enter_context(patch.object(base, name, MagicMock(return_value={})))
    return stack


def _raise(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("simulated failure")


def _assert_contract(testcase: unittest.TestCase, result: Any) -> None:
    testcase.assertIsInstance(result, dict)
    testcase.assertIn("success", result)
    testcase.assertIsInstance(result["success"], bool)


class TestStageContractExamples(unittest.TestCase):
    """Example cases, including the exploration case from task 1.3."""

    def test_invalid_json_body_with_raising_work_returns_failure(self) -> None:
        # Before the fix, the except block re-ran json.loads on the bad body and raised.
        with _patched():
            result = base.run_stage_handler(
                {"body": "not json {"}, None,
                stage_name="sf2-stage-planning", work=_raise, persist=lambda *a: [],
            )
        _assert_contract(self, result)
        self.assertFalse(result["success"])
        self.assertEqual(result["deploymentId"], "unknown")

    def test_clean_stage_path_succeeds(self) -> None:
        with _patched():
            result = base.run_stage_handler(
                {"deploymentId": "d-1"}, None, stage_name="sf2-stage-ir",
                work=lambda state, dep: {"summary": {"ok": True}}, persist=lambda *a: ["k"],
            )
        self.assertIs(result["success"], True)
        self.assertEqual(result["deploymentId"], "d-1")

    def test_qa_gate_returning_non_dict_fails(self) -> None:
        with _patched():
            result = base.run_qa_handler(
                {"deploymentId": "d-2"}, None, gate_name="production", gate_fn=lambda s: "ok",
            )
        _assert_contract(self, result)
        self.assertFalse(result["success"])
        self.assertEqual(result["deploymentId"], "d-2")

    def test_qa_invalid_json_body_fails(self) -> None:
        with _patched():
            result = base.run_qa_handler(
                {"body": "["}, None, gate_name="production", gate_fn=lambda s: {"passed": True},
            )
        self.assertFalse(result["success"])
        self.assertEqual(result["deploymentId"], "unknown")


json_values = st.recursive(
    st.none() | st.booleans() | st.integers() | st.text(max_size=8),
    lambda children: st.lists(children, max_size=3) | st.dictionaries(st.text(max_size=6), children, max_size=3),
    max_leaves=6,
)
events = st.fixed_dictionaries(
    {},
    optional={
        "body": st.text(max_size=20) | st.just('{"deploymentId": "d-9"}') | st.just("[1]"),
        "Payload": json_values,
        "deploymentId": st.text(min_size=1, max_size=8),
        "init": st.booleans(),
    },
)
outcomes = st.sampled_from(["dict", "non_dict", "raise"])


def _work_for(outcome: str):
    if outcome == "raise":
        return _raise
    if outcome == "non_dict":
        return lambda state, dep: "not a dict"
    return lambda state, dep: {"summary": {"ok": True}}


def _clean_payload(event: Dict[str, Any]) -> bool:
    """True when parse_event yields a dict (the handler can read the payload)."""
    try:
        return isinstance(base.parse_event(event), dict)
    except Exception:
        return False


class TestStageContractProperty(unittest.TestCase):
    """Feature: sf2-choice-state-runtime-crash, Property 1: Stage handler contract."""

    @settings(max_examples=200, deadline=None)
    @given(event=events, work=outcomes, persist_raises=st.booleans())
    def test_run_stage_handler_contract(self, event: Dict[str, Any], work: str, persist_raises: bool) -> None:
        persist = _raise if persist_raises else (lambda *a: [])
        with _patched():
            result = base.run_stage_handler(
                event, None, stage_name="sf2-stage-backend", work=_work_for(work), persist=persist,
            )
        _assert_contract(self, result)
        clean = _clean_payload(event) and work == "dict" and not persist_raises
        self.assertIs(result["success"], clean)

    @settings(max_examples=200, deadline=None)
    @given(event=events, gate=outcomes, passed=st.booleans())
    def test_run_qa_handler_contract(self, event: Dict[str, Any], gate: str, passed: bool) -> None:
        if gate == "raise":
            gate_fn = _raise
        elif gate == "non_dict":
            gate_fn = lambda s: ["x"]  # noqa: E731
        else:
            gate_fn = lambda s: {"passed": passed, "issues": [] if passed else ["bad"]}  # noqa: E731
        with _patched():
            result = base.run_qa_handler(event, None, gate_name="production", gate_fn=gate_fn)
        _assert_contract(self, result)
        clean = _clean_payload(event) and gate == "dict" and passed
        self.assertIs(result["success"], clean)


if __name__ == "__main__":
    unittest.main()
