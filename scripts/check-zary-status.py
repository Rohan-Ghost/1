#!/usr/bin/env python3
import boto3

ddb = boto3.resource("dynamodb", region_name="us-east-1")
for table_name, key in [("zappora-projects", {"project_id": "app_bac0b6d8eaa0"}), ("zappora-tenants", {"tenant_id": "tenant_zary"})]:
    item = ddb.Table(table_name).get_item(Key=key).get("Item") or {}
    print(f"=== {table_name} ===")
    for k in ("live_url", "liveUrl", "websiteUrl", "status", "deployment_status", "apiUrl", "modules", "features"):
        if k in item:
            print(k, ":", item[k])
