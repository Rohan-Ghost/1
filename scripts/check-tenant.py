#!/usr/bin/env python3
import boto3

ddb = boto3.resource("dynamodb", region_name="us-east-1")
item = ddb.Table("zappora-tenants").get_item(Key={"tenant_id": "tenant_zary"}).get("Item")
print("tenant exists:", bool(item))
if item:
    print("apiUrl:", item.get("apiUrl"))
    print("vertical:", item.get("vertical"))
    print("plan_id:", item.get("plan_id"))
