#!/usr/bin/env python3
"""Patch tenant_zary modules for Growth entitlements before redeploy."""
import boto3
from tenant_runtime.provisioner import _modules_for_features
from services.plan_entitlements import resolve_entitlements

ddb = boto3.resource("dynamodb", region_name="us-east-1")
table = ddb.Table("zappora-tenants")
tenant_id = "tenant_zary"
existing = table.get_item(Key={"tenant_id": tenant_id}).get("Item") or {}
ent = resolve_entitlements("growth_monthly", [
    "Analytics", "Payments", "Booking", "CRM", "WhatsApp", "Email", "Maps",
    "AI Assistant", "Marketing", "Role Management",
])
modules = _modules_for_features(ent["enabledFeatures"], "A")
table.put_item(Item={
    **existing,
    "features": ent["enabledFeatures"],
    "modules": {**(existing.get("modules") or {}), **modules},
    "api_modules": ent["apiModules"],
    "plan_id": "growth",
})
print("patched", tenant_id, "modules:", list(modules.keys()))
