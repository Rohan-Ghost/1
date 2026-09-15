#!/usr/bin/env python3
"""Provision Cognito users for an existing tenant from DynamoDB USER seeds."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zappora-backend"))

import boto3

from tenant_runtime.cognito_provisioner import provision_cognito_users, users_from_seeds


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant-id", required=True)
    args = parser.parse_args()

    ddb = boto3.resource("dynamodb", region_name="us-east-1")
    table = ddb.Table("zappora-tenant-data")
    resp = table.query(
        KeyConditionExpression="tenant_id = :t AND begins_with(entity_sk, :prefix)",
        ExpressionAttributeValues={":t": args.tenant_id, ":prefix": "USER#"},
    )
    seeds = []
    for item in resp.get("Items", []):
        seeds.append(
            {
                "entity_type": "USER",
                "data": {
                    "email": item.get("email"),
                    "name": item.get("name"),
                    "role": item.get("role"),
                },
            }
        )
    users = users_from_seeds(seeds)
    result = provision_cognito_users(args.tenant_id, users)
    print(result)
    return 0 if not result.get("errors") else 1


if __name__ == "__main__":
    raise SystemExit(main())
