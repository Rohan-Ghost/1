"""
Seed subscription plans into DynamoDB (optional metadata store).

Pricing amounts are authoritative in services/plans_catalog.py.
Run manually after deploying the plans table:

    PLANS_TABLE=zappora-plans python -m infra.seed_plans
"""

import os

import boto3

from services.plans_catalog import list_active_plans


def seed(table_name: str | None = None) -> int:
    table_name = table_name or os.environ.get("PLANS_TABLE")
    if not table_name:
        raise EnvironmentError("PLANS_TABLE environment variable is required.")

    table = boto3.resource("dynamodb").Table(table_name)
    count = 0

    for plan in list_active_plans():
        table.put_item(
            Item={
                "plan_id": plan["plan_id"],
                "plan_name": plan["plan_name"],
                "amount": plan["amount"],
                "currency": plan["currency"],
                "billing_period": plan["billing_period"],
                "catalog_plan_id": plan["catalog_plan_id"],
                "trial_days": plan["trial_days"],
                "active": plan["active"],
                "metadata": {
                    "monthly_price_inr": plan["amount"] // 100,
                },
            }
        )
        count += 1

    return count


if __name__ == "__main__":
    seeded = seed()
    print(f"Seeded {seeded} plan(s) into {os.environ.get('PLANS_TABLE')}")
