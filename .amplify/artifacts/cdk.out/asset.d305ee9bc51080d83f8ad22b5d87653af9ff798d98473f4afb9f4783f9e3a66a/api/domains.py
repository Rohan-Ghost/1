from typing import Any, Dict


def validate_domain(payload: Dict[str, Any]) -> Dict[str, Any]:
    domain = str(payload.get("domain", "")).strip().lower()
    mode = payload.get("mode", "custom")

    if mode == "free":
        return {
            "success": True,
            "domain": domain,
            "available": True,
            "sslReady": True,
            "dnsReady": True,
            "message": "Free zappora.app subdomain reserved.",
        }

    valid_format = bool(domain) and "." in domain and len(domain) > 3
    unavailable = {"example.com", "test.com", "taken.zappora.app"}

    return {
        "success": valid_format,
        "domain": domain,
        "available": valid_format and domain not in unavailable,
        "sslReady": False,
        "dnsReady": mode != "buy" and valid_format,
        "message": "Domain validation completed." if valid_format else "Enter a valid domain.",
    }
