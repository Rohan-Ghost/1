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
ACCOUNT = "386441242657"
SF_ARN = f"arn:aws:states:{REGION}:{ACCOUNT}:stateMachine:sf2-production-deployment"
PAYMENTS_TABLE = "zappora-payments"


def _load_payment(ddb, *, payment_id: str = "", razorpay_payment_id: str = "") -> dict:
    table = ddb.Table(PAYMENTS_TABLE)
    if payment_id:
        item = table.get_item(Key={"payment_id": payment_id}).get("Item")
        if item:
            return item
    if razorpay_payment_id:
        resp = table.query(
            IndexName="by-razorpay-payment",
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
    args = parser.parse_args()

    ddb = boto3.resource("dynamodb", region_name=REGION)
    sfn = boto3.client("stepfunctions", region_name=REGION)

    razorpay_payment_id = args.razorpay_payment_id or ""
    payment_id = args.payment_id or ""
    if args.execution_name:
        if args.execution_name.startswith("pay-"):
            razorpay_payment_id = f"pay_{args.execution_name[4:]}"
        else:
            raise SystemExit("execution-name must start with pay-")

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

    print(f"Retrying payment {payment_id} ({razorpay_payment_id})")
    print(f"  original execution: {original_name}")
    print(f"  new execution:      {retry_name}")

    try:
        resp = sfn.start_execution(
            stateMachineArn=SF_ARN,
            name=retry_name,
            input=json.dumps(payload),
        )
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "ExecutionAlreadyExists":
            arn = f"arn:aws:states:{REGION}:{ACCOUNT}:execution:sf2-production-deployment:{retry_name}"
            print(f"Execution already exists: {arn}")
            return 0
        raise

    table = ddb.Table(PAYMENTS_TABLE)
    table.update_item(
        Key={"payment_id": payment_id},
        UpdateExpression=(
            "SET execution_arn = :arn, deployment_id = :did, sf_triggered_at = :ts, sf_retry_of = :orig"
        ),
        ExpressionAttributeValues={
            ":arn": resp["executionArn"],
            ":did": retry_name,
            ":ts": datetime.now(timezone.utc).isoformat(),
            ":orig": original_name,
        },
    )
    print(f"Started: {resp['executionArn']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
