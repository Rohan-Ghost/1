#!/usr/bin/env python3
"""Start sf2 for captured payments missing execution_arn. Requires boto3."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

REGION = "us-east-1"
TABLE = "zappora-payments"
SF_ARN = "arn:aws:states:us-east-1:343665659284:stateMachine:sf2-production-deployment"
ACCOUNT = "343665659284"


def _payment_key(payment_id: str) -> dict:
    """Mirrors zappora-backend/services/payments_schema.py (live table is keyed pk/sk)."""
    return {"pk": f"PAYMENT#{payment_id}", "sk": "PAYMENT"}


def main() -> int:
    ddb = boto3.resource("dynamodb", region_name=REGION)
    sfn = boto3.client("stepfunctions", region_name=REGION)
    table = ddb.Table(TABLE)

    stuck = []
    for item in table.scan().get("Items", []):
        if item.get("status") == "captured" and item.get("deploy_payload") and not item.get("execution_arn"):
            stuck.append(item)

    if not stuck:
        print("No stuck payments.")
        return 0

    print(f"Found {len(stuck)} stuck payment(s).")
    for item in stuck:
        payment_id = item["payment_id"]
        razorpay_payment_id = item["razorpay_payment_id"]
        execution_name = f"pay-{razorpay_payment_id[-16:]}"
        payload = item["deploy_payload"]
        if isinstance(payload, str):
            payload = json.loads(payload)

        print(f"Starting sf2: {payment_id} -> {execution_name}")
        try:
            resp = sfn.start_execution(
                stateMachineArn=SF_ARN,
                name=execution_name,
                input=json.dumps(payload),
            )
            table.update_item(
                Key=_payment_key(payment_id),
                UpdateExpression="SET execution_arn = :arn, deployment_id = :did, sf_triggered_at = :ts",
                ExpressionAttributeValues={
                    ":arn": resp["executionArn"],
                    ":did": execution_name,
                    ":ts": datetime.now(timezone.utc).isoformat(),
                },
            )
            print(f"  OK {resp['executionArn']}")
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "ExecutionAlreadyExists":
                raise
            arn = f"arn:aws:states:{REGION}:{ACCOUNT}:execution:sf2-production-deployment:{execution_name}"
            table.update_item(
                Key=_payment_key(payment_id),
                UpdateExpression="SET execution_arn = :arn, deployment_id = :did",
                ExpressionAttributeValues={":arn": arn, ":did": execution_name},
            )
            print(f"  Already exists {arn}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
