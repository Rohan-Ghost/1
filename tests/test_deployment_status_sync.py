"""Deployment status polling must survive legacy v1 execution ARNs."""

from unittest.mock import MagicMock, patch

from services.step_functions_service import (
    _infer_status_from_record,
    is_deployment_complete,
    normalize_deployment_status,
    resolve_effective_execution_arn,
)


def test_normalize_deployment_status_maps_live_to_ready():
    assert normalize_deployment_status("live") == "ready"
    assert is_deployment_complete("live")


def test_infer_ready_from_finalize_checkpoint():
    record = {
        "status": "queued",
        "percent": 100,
        "stages": [{"stage": "sf2-stage-finalize", "status": "completed"}],
    }
    assert _infer_status_from_record(record) == "ready"


@patch("services.step_functions_service._client")
@patch("services.step_functions_service.state_machine_arn")
def test_resolve_effective_execution_arn_prefers_v2_success(mock_sm_arn, mock_client_factory):
    v1_arn = "arn:aws:states:us-east-1:1:execution:sf2-production-deployment:pay-y_test"
    v2_arn = "arn:aws:states:us-east-1:1:execution:sf2-production-deployment-v2:pay-y_test"
    mock_sm_arn.side_effect = lambda kind: {
        "production_v2": "arn:aws:states:us-east-1:1:stateMachine:sf2-production-deployment-v2",
        "production_v1": "arn:aws:states:us-east-1:1:stateMachine:sf2-production-deployment",
    }[kind]

    client = MagicMock()

    def describe(executionArn):
        if executionArn == v1_arn:
            raise client.exceptions.ExecutionDoesNotExist(
                {"Error": {"Code": "ExecutionDoesNotExist", "Message": "missing"}},
                "DescribeExecution",
            )
        if executionArn == v2_arn:
            return {"status": "SUCCEEDED"}
        raise client.exceptions.ExecutionDoesNotExist(
            {"Error": {"Code": "ExecutionDoesNotExist", "Message": "missing"}},
            "DescribeExecution",
        )

    client.describe_execution.side_effect = describe
    client.exceptions.ExecutionDoesNotExist = type("ExecutionDoesNotExist", (Exception,), {})
    mock_client_factory.return_value = client

    resolved = resolve_effective_execution_arn("pay-y_test", v1_arn)
    assert resolved == v2_arn
