#!/usr/bin/env python3
"""Retry a failed SF2 production deployment after fixing the pipeline."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

REGION = "us-east-1"
ACCOUNT = "343665659284"
SF_ARN_V2 = f"arn:aws:states:{REGION}:{ACCOUNT}:stateMachine:sf2-production-deployment-v2"
SF_ARN_V1 = f"arn:aws:states:{REGION}:{ACCOUNT}:stateMachine:sf2-production-deployment"
PAYMENTS_TABLE = "zappora-payments"
# Mirrors zappora-backend/services/payments_schema.py (live table is keyed pk/sk).
PAYMENTS_GSI_BY_RAZORPAY_PAYMENT = "payment-id-index"


def _payment_key(payment_id: str) -> dict:
    return {"pk": f"PAYMENT#{payment_id}", "sk": "PAYMENT"}


def _load_payment(ddb, *, payment_id: str = "", razorpay_payment_id: str = "") -> dict:
    table = ddb.Table(PAYMENTS_TABLE)
    if payment_id:
        item = table.get_item(Key=_payment_key(payment_id)).get("Item")
        if item:
            return item
    if razorpay_payment_id:
        resp = table.query(
            IndexName=PAYMENTS_GSI_BY_RAZORPAY_PAYMENT,
            KeyConditionExpression="razorpay_payment_id = :pid",
            ExpressionAttributeValues={":pid": razorpay_payment_id},
            Limit=1,
        )
        items = resp.get("Items") or []
        if items:
            return items[0]
    raise SystemExit("Payment record not found.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Retry failed SF2 deploy for a captured payment.")
    parser.add_argument("--execution-name", help="Failed Step Functions execution name, e.g. pay-y_TcHMNK8kVnBSm6")
    parser.add_argument("--razorpay-payment-id", help="Razorpay payment id, e.g. pay_TcHMNK8kVnBSm6")
    parser.add_argument("--payment-id", help="Internal payment_id from zappora-payments")
    parser.add_argument("--suffix", default="r1", help="Suffix for the new execution name")
    parser.add_argument(
        "--failed-execution-arn",
        help="Reuse input from a failed Step Functions execution (v2 recommended)",
    )
    parser.add_argument(
        "--pipeline-version",
        choices=("v1", "v2"),
        default="v2",
        help="Production pipeline version (default: v2)",
    )
    args = parser.parse_args()

    ddb = boto3.resource("dynamodb", region_name=REGION)
    sfn = boto3.client("stepfunctions", region_name=REGION)
    pipeline_version = args.pipeline_version
    state_machine_arn = SF_ARN_V2 if pipeline_version == "v2" else SF_ARN_V1
    state_machine_name = state_machine_arn.rsplit(":", 1)[-1]

    payload: dict = {}
    payment: dict | None = None
    payment_id = args.payment_id or ""
    razorpay_payment_id = args.razorpay_payment_id or ""
    original_name = ""

    if args.failed_execution_arn:
        failed = sfn.describe_execution(executionArn=args.failed_execution_arn)
        original_name = failed["name"]
        payload = json.loads(failed.get("input") or "{}")
        if not payload:
            raise SystemExit("Failed execution has no input payload.")
        retry_name = f"{original_name}-{args.suffix}"
    else:
        if args.execution_name:
            original_name = args.execution_name
            if args.execution_name.startswith("pay-"):
                razorpay_payment_id = f"pay_{args.execution_name[4:]}"
            failed_arn = (
                f"arn:aws:states:{REGION}:{ACCOUNT}:execution:"
                f"sf2-production-deployment-v2:{args.execution_name}"
            )
            try:
                failed = sfn.describe_execution(executionArn=failed_arn)
                payload = json.loads(failed.get("input") or "{}")
                retry_name = f"{original_name}-{args.suffix}"
            except ClientError:
                if not args.execution_name.startswith("pay-"):
                    raise SystemExit("execution-name must start with pay- or be a valid v2 execution id")

        if not payload:
            payment = _load_payment(
                ddb,
                payment_id=payment_id,
                razorpay_payment_id=razorpay_payment_id,
            )
            payment_id = payment["payment_id"]
            razorpay_payment_id = payment.get("razorpay_payment_id") or razorpay_payment_id
            original_name = payment.get("sf_retry_of") or payment.get("deployment_id") or f"pay-{razorpay_payment_id[-16:]}"
            if original_name.startswith("pay-") and "-r" in original_name:
                original_name = original_name.split("-r", 1)[0]
            retry_name = f"{original_name}-{args.suffix}"
            payload = payment.get("deploy_payload") or {}
            if isinstance(payload, str):
                payload = json.loads(payload)
            if not payload:
                raise SystemExit("Payment has no deploy_payload.")

    payload = {**payload, "pipelineVersion": pipeline_version, "paymentVerified": True, "source": payload.get("source", "api_deploy")}

    if payment:
        print(f"Retrying payment {payment_id} ({razorpay_payment_id})")
    print(f"  original execution: {original_name or retry_name.split(f'-{args.suffix}')[0]}")
    print(f"  new execution:      {retry_name}")
    print(f"  state machine:      {state_machine_name}")

    try:
        resp = sfn.start_execution(
            stateMachineArn=state_machine_arn,
            name=retry_name,
            input=json.dumps(payload),
        )
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "ExecutionAlreadyExists":
            arn = f"arn:aws:states:{REGION}:{ACCOUNT}:execution:{state_machine_name}:{retry_name}"
            print(f"Execution already exists: {arn}")
            return 0
        raise

    if payment_id:
        table = ddb.Table(PAYMENTS_TABLE)
        table.update_item(
            Key=_payment_key(payment_id),
            UpdateExpression=(
                "SET execution_arn = :arn, deployment_id = :did, sf_triggered_at = :ts, sf_retry_of = :orig"
            ),
            ExpressionAttributeValues={
                ":arn": resp["executionArn"],
                ":did": retry_name,
                ":ts": datetime.now(timezone.utc).isoformat(),
                ":orig": original_name or retry_name.split(f"-{args.suffix}")[0],
            },
        )
    print(f"Started: {resp['executionArn']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
