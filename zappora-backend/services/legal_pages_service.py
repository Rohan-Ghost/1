"""Provision privacy policy, terms, and refund pages alongside live web deploy."""

from __future__ import annotations

from typing import Any, Dict

from compliance.legal_templates import legal_content_for_vertical
from services.artifact_service import PREVIEW_BUCKET, PREVIEW_CLOUDFRONT_DOMAIN, _s3


def _legal_html(title: str, app_name: str, body_paragraphs: list[str]) -> str:
    paragraphs = "".join(f"<p>{p}</p>" for p in body_paragraphs)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>{title} — {app_name}</title>
  <style>body{{font-family:system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem;line-height:1.6;color:#111}}
  h1{{font-size:1.5rem}} a{{color:#6d28d9}} footer{{margin-top:2rem;font-size:0.85rem;color:#64748b}}</style>
</head>
<body>
  <h1>{title}</h1>
  {paragraphs}
  <footer>
    <p><a href="../index.html">← Back to {app_name}</a> ·
    <a href="privacy.html">Privacy</a> ·
    <a href="terms.html">Terms</a> ·
    <a href="refund.html">Refund Policy</a></p>
  </footer>
</body>
</html>"""


def publish_legal_pages(
    *,
    project_id: str,
    app_name: str,
    organization: Dict[str, Any] | None = None,
    vertical: str = "",
    category: str = "",
) -> Dict[str, str]:
    """Upload privacy + terms + refund HTML to live/{project_id}/legal/ (industry-standard per vertical)."""
    org = organization or {}
    company = org.get("companyName") or app_name or "Business"
    phone = org.get("phone") or "Contact via website"
    address = (org.get("address") or "").replace("\n", ", ")

    content = legal_content_for_vertical(
        vertical=vertical,
        category=category,
        app_name=app_name,
        company=company,
        phone=phone,
        address=address,
    )

    pages = {
        "privacy.html": _legal_html("Privacy Policy", app_name, content["privacy"]),
        "terms.html": _legal_html("Terms & Conditions", app_name, content["terms"]),
        "refund.html": _legal_html("Refund & Cancellation Policy", app_name, content["refund"]),
    }

    client = _s3()
    base_key = f"live/{project_id}/legal"
    for filename, html in pages.items():
        client.put_object(
            Bucket=PREVIEW_BUCKET,
            Key=f"{base_key}/{filename}",
            Body=html.encode("utf-8"),
            ContentType="text/html; charset=utf-8",
        )

    cdn = PREVIEW_CLOUDFRONT_DOMAIN
    base_url = f"https://{cdn}/live/{project_id}/legal"
    return {
        "privacyPolicyUrl": f"{base_url}/privacy.html",
        "termsUrl": f"{base_url}/terms.html",
        "refundPolicyUrl": f"{base_url}/refund.html",
        "legalVertical": content["vertical"],
    }
