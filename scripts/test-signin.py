#!/usr/bin/env python3
import json
import urllib.error
import urllib.request

api = "https://unqwouw33f.execute-api.us-east-1.amazonaws.com/api/v1/apps/tenant_zary"
for email in ("admin@zary.in", "owner@zary.in", "stylist@zary.in"):
    payload = json.dumps({"email": email, "password": "Admin@123"}).encode()
    req = urllib.request.Request(
        f"{api}/auth/signin",
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode())
            print(email, "OK", body.get("mode"), bool(body.get("accessToken")))
    except urllib.error.HTTPError as exc:
        print(email, "HTTP", exc.code, exc.read()[:200])
