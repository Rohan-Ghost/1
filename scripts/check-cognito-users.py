#!/usr/bin/env python3
import boto3

client = boto3.client("cognito-idp", region_name="us-east-1")
pool = "us-east-1_QV5rdAsN8"
for email in ("admin@zary.in", "owner@zary.in"):
    resp = client.list_users(UserPoolId=pool, Filter=f'email = "{email}"')
    users = resp.get("Users", [])
    print(email, "found:", len(users))
    for u in users:
        print(" ", u["Username"], u.get("UserStatus"))
