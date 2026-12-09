"""
Pre-deploy guard: live DynamoDB key schemas must match config/aws-production.json.

The Step 10 outage happened because code wrote ``workspace_id`` to a table keyed
by ``user_id``. Code is unit-tested against ``dynamodb.keySchemas``; this script
checks that the documented schemas still match the live tables (read-only).

Usage: python scripts/check_dynamodb_key_schema.py [--profile zappora]
Exit code 0 = all match, 1 = drift or error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

import boto3

CONFIG = Path(__file__).resolve().parent.parent / "config" / "aws-production.json"


def expected_schemas() -> Dict[str, List[str]]:
    return json.loads(CONFIG.read_text(encoding="utf-8-sig"))["dynamodb"]["keySchemas"]


def expected_indexes() -> Dict[str, Dict[str, List[str]]]:
    """GSIs the code queries (table -> index -> [hash, range])."""
    raw = json.loads(CONFIG.read_text(encoding="utf-8-sig"))["dynamodb"].get("globalSecondaryIndexes", {})
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def _ordered(schema: List[Dict[str, str]]) -> List[str]:
    return [k["AttributeName"] for k in sorted(schema, key=lambda k: 0 if k["KeyType"] == "HASH" else 1)]


def live_key_names(client, table: str) -> List[str]:
    return _ordered(client.describe_table(TableName=table)["Table"]["KeySchema"])


def live_index_keys(client, table: str) -> Dict[str, List[str]]:
    gsis = client.describe_table(TableName=table)["Table"].get("GlobalSecondaryIndexes", [])
    return {g["IndexName"]: _ordered(g["KeySchema"]) for g in gsis}


def index_drift(client, expected: Dict[str, Dict[str, List[str]]]) -> int:
    """Print and count GSIs that are missing or keyed differently on the live table."""
    drift = 0
    for table, indexes in expected.items():
        live = live_index_keys(client, table)
        for name, keys in indexes.items():
            ok = live.get(name) == keys
            drift += 0 if ok else 1
            print(f"{'OK      ' if ok else 'DRIFT   '}{table} GSI {name}: live={live.get(name)} config={keys}")
    return drift


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default=None)
    parser.add_argument("--region", default="us-east-1")
    args = parser.parse_args()
    client = boto3.Session(profile_name=args.profile, region_name=args.region).client("dynamodb")

    drift = 0
    for table, expected in expected_schemas().items():
        try:
            live = live_key_names(client, table)
        except client.exceptions.ResourceNotFoundException:
            print(f"MISSING  {table}")
            drift += 1
            continue
        status = "OK      " if live == expected else "DRIFT   "
        if live != expected:
            drift += 1
        print(f"{status}{table}: live={live} config={expected}")
    drift += index_drift(client, expected_indexes())
    return 1 if drift else 0


if __name__ == "__main__":
    sys.exit(main())
