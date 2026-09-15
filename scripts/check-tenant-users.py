#!/usr/bin/env python3
import json
import boto3

ddb = boto3.resource("dynamodb", region_name="us-east-1")
table = ddb.Table("zappora-tenant-data")
resp = table.query(
    KeyConditionExpression="tenant_id = :t AND begins_with(entity_sk, :prefix)",
    ExpressionAttributeValues={":t": "tenant_zary", ":prefix": "USER#"},
)
for item in resp.get("Items", []):
    print(json.dumps(item, default=str)[:500])
