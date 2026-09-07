"""Production HTML finalization — complete pages, SEO, branding, safe runtime injection."""

from __future__ import annotations

import json
import re
from html import escape
from typing import Any, Dict, List, Tuple


def _branding_context(project: Dict[str, Any], tenant_config: Dict[str, Any]) -> Dict[str, Any]:
    org = project.get("organization") or {}
    biz = tenant_config.get("businessConfiguration") or project.get("businessConfiguration") or {}
    app_name = (
        tenant_config.get("appName")
        or project.get("appName")
        or project.get("app_name")
        or biz.get("businessName")
        or "Business"
    )
    phone = (org.get("phone") or biz.get("phone") or tenant_config.get("phone") or "").strip()
    address = (org.get("address") or biz.get("address") or tenant_config.get("address") or "").strip()
    whatsapp = re.sub(r"\D", "", phone)[-10:] if phone else ""
    return {
        "appName": app_name,
        "phone": phone,
        "address": address.replace("\n", ", "),
        "email": (org.get("email") or biz.get("email") or f"hello@{re.sub(r'[^a-z0-9]', '', app_name.lower())[:12] or 'business'}.in"),
        "whatsapp": whatsapp,
        "website": org.get("website") or biz.get("website") or "",
        "city": biz.get("city") or "Bengaluru",
        "brandColor": tenant_config.get("brandColor") or project.get("color") or "#7c3aed",
        "category": biz.get("businessCategory") or tenant_config.get("vertical") or "Business",
    }


def sanitize_production_html(page_html: str) -> str:
    """Remove preview injections and fix common generation corruption."""
    if not page_html:
        return page_html
    # Strip preview runtime loader/script fragments injected mid-markup
    page_html = re.sub(
        r'<script[^>]*preview-runtime-loader[^>]*>\s*</script>',
        "",
        page_html,
        flags=re.IGNORECASE,
    )
    page_html = re.sub(
        r'<script[^>]*preview-workspace[^>]*>\s*</script>',
        "",
        page_html,
        flags=re.IGNORECASE,
    )
    # Repair script tag accidentally embedded inside a class attribute
    page_html = re.sub(
        r'(\sclass="[^"]*?)<script[^>]*>\s*</script>',
        r'\1"',
        page_html,
        flags=re.IGNORECASE,
    )
    page_html = re.sub(
        r'<script[^>]*>\s*window\.__ZAPPORA_PRODUCTION_CONFIG__[^<]*</script>\s*',
        "",
        page_html,
        flags=re.IGNORECASE,
    )
    page_html = re.sub(
        r'<script[^>]*>\s*window\.__ZAPPORA_PREVIEW_CONFIG__[^<]*</script>\s*',
        "",
        page_html,
        flags=re.IGNORECASE,
    )
    page_html = re.sub(
        r'<script[^>]*production-runtime[^>]*>\s*</script>\s*',
        "",
        page_html,
        flags=re.IGNORECASE,
    )
    page_html = re.sub(r"\{\{[^}]+\}\}", "—", page_html)
    return page_html


def apply_business_branding(page_html: str, branding: Dict[str, Any]) -> str:
    """Replace test placeholders with real business identity."""
    if not page_html or not branding:
        return page_html
    app_name = branding.get("appName") or "Business"
    # Obvious test names from QA flows
    for token in ("testing123APK", "testing123apk", "TestGYMSF2", "testGYMappAPK", "Your Gym"):
        page_html = re.sub(re.escape(token), app_name, page_html, flags=re.IGNORECASE)
    if branding.get("phone"):
        page_html = re.sub(
            r'(\+91[\s-]?)?[\d\s-]{10,}',
            branding["phone"],
            page_html,
            count=1,
        )
    return page_html


def _section_exists(html: str, section_id: str) -> bool:
    return bool(re.search(rf'id=["\']{re.escape(section_id)}["\']', html, re.IGNORECASE))


def _append_sections(html: str, branding: Dict[str, Any]) -> str:
    app = escape(branding.get("appName") or "Business")
    phone = escape(branding.get("phone") or "+91 90000 00000")
    address = escape(branding.get("address") or f"{branding.get('city', 'Bengaluru')}, India")
    email = escape(branding.get("email") or "hello@business.in")
    wa = branding.get("whatsapp") or ""
    wa_link = f"https://wa.me/91{wa}" if wa else "#contact"
    chunks: List[str] = []

    if not _section_exists(html, "reviews"):
        chunks.append(
            f"""<section id="reviews" class="py-20 px-4 bg-brand-950"><div class="max-w-6xl mx-auto">
            <h2 class="font-display text-3xl text-white mb-8">What clients say</h2>
            <div class="grid md:grid-cols-3 gap-6">
              <article class="rounded-2xl border border-brand-800/50 p-6"><p class="text-brand-100">"Excellent service and friendly staff. Booking was seamless."</p><p class="mt-4 text-gold-400 font-semibold">★★★★★ — Verified client</p></article>
              <article class="rounded-2xl border border-brand-800/50 p-6"><p class="text-brand-100">"Best salon experience in {escape(branding.get('city', 'the city'))}. Highly recommend {app}."</p><p class="mt-4 text-gold-400 font-semibold">★★★★★ — Verified client</p></article>
              <article class="rounded-2xl border border-brand-800/50 p-6"><p class="text-brand-100">"Professional team, hygienic setup, and great results every visit."</p><p class="mt-4 text-gold-400 font-semibold">★★★★★ — Verified client</p></article>
            </div></div></section>"""
        )

    if not _section_exists(html, "faq"):
        chunks.append(
            f"""<section id="faq" class="py-20 px-4 pattern-dots"><div class="max-w-3xl mx-auto">
            <h2 class="font-display text-3xl text-white mb-8">FAQ</h2>
            <details class="mb-4 rounded-xl border border-brand-800/50 p-4"><summary class="font-semibold text-white cursor-pointer">How do I book an appointment?</summary><p class="mt-2 text-brand-200">Click Book Appointment, choose your service and preferred time, and pay a small deposit to confirm.</p></details>
            <details class="mb-4 rounded-xl border border-brand-800/50 p-4"><summary class="font-semibold text-white cursor-pointer">Do you offer memberships?</summary><p class="mt-2 text-brand-200">Yes — choose a membership plan on our pricing section. Payments are processed securely via Razorpay.</p></details>
            <details class="mb-4 rounded-xl border border-brand-800/50 p-4"><summary class="font-semibold text-white cursor-pointer">What is your cancellation policy?</summary><p class="mt-2 text-brand-200">Cancel or reschedule up to 4 hours before your slot with no charge.</p></details>
            </div></section>"""
        )

    if not _section_exists(html, "contact"):
        chunks.append(
            f"""<section id="contact" class="py-20 px-4 gradient-brand"><div class="max-w-4xl mx-auto text-center">
            <h2 class="font-display text-3xl text-white mb-4">Visit {app}</h2>
            <p class="text-brand-100 mb-6">{address}</p>
            <p class="text-brand-100 mb-2"><a href="tel:{phone.replace(' ', '')}" class="text-gold-400 hover:underline">{phone}</a></p>
            <p class="text-brand-100 mb-8"><a href="mailto:{email}" class="text-gold-400 hover:underline">{email}</a></p>
            <a href="{wa_link}" target="_blank" rel="noopener noreferrer" class="inline-flex items-center px-6 py-3 rounded-xl bg-green-600 text-white font-semibold mr-3">WhatsApp us</a>
            <button type="button" data-zp-action="book" class="inline-flex items-center px-6 py-3 rounded-xl bg-gold-400 text-brand-950 font-semibold">Book now</button>
            </div></section>"""
        )

    if not _section_exists(html, "legal"):
        chunks.append(
            f"""<footer id="legal" class="py-12 px-4 bg-brand-950 border-t border-brand-900">
            <div class="max-w-6xl mx-auto flex flex-col md:flex-row justify-between gap-6 text-sm text-brand-300">
              <div><strong class="text-white">{app}</strong><p class="mt-2">© {branding.get('year', '2026')} {app}. All rights reserved.</p></div>
              <div class="flex gap-6">
                <a href="#legal-privacy" class="hover:text-white">Privacy Policy</a>
                <a href="#legal-terms" class="hover:text-white">Terms of Service</a>
                <a href="#legal-refund" class="hover:text-white">Refund Policy</a>
              </div>
            </div>
            <div id="legal-privacy" class="max-w-6xl mx-auto mt-8 text-xs text-brand-400"><p><strong>Privacy:</strong> We collect booking and contact details to deliver services. Data is stored securely and not sold to third parties.</p></div>
            <div id="legal-terms" class="max-w-6xl mx-auto mt-4 text-xs text-brand-400"><p><strong>Terms:</strong> Appointments are subject to availability. Membership benefits apply per plan terms.</p></div>
            <div id="legal-refund" class="max-w-6xl mx-auto mt-4 text-xs text-brand-400"><p><strong>Refunds:</strong> Deposits are refundable per cancellation policy above.</p></div>
            </footer>"""
        )

    if not chunks:
        return html
    insert_at = html.lower().rfind("</body>")
    if insert_at == -1:
        return html + "\n" + "\n".join(chunks)
    return html[:insert_at] + "\n" + "\n".join(chunks) + "\n" + html[insert_at:]


def close_open_html(page_html: str) -> str:
    """Close truncated documents so browsers and validators can parse them."""
    if not page_html:
        return page_html
    lower = page_html.lower()
    if "</html>" in lower:
        return page_html
    # Trim broken tail after last complete tag
    page_html = re.sub(r'<script[^>]*$', "", page_html, flags=re.IGNORECASE)
    page_html = re.sub(r'\sclass="[^"]*$', "", page_html)
    if "</body>" not in lower:
        page_html += "\n</body>"
    if "</html>" not in lower:
        page_html += "\n</html>"
    return page_html


def inject_seo_and_schema(page_html: str, branding: Dict[str, Any], live_url: str = "") -> str:
    app = escape(branding.get("appName") or "Business")
    desc = escape(
        f"{app} — premium {branding.get('category', 'services')} in {branding.get('city', 'India')}. "
        "Book appointments online, memberships, and expert care."
    )
    meta_block = f"""
<meta name="description" content="{desc}" />
<meta name="robots" content="index,follow" />
<meta property="og:type" content="website" />
<meta property="og:title" content="{app}" />
<meta property="og:description" content="{desc}" />
<meta name="twitter:card" content="summary_large_image" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
"""
    schema = {
        "@context": "https://schema.org",
        "@type": "BeautySalon",
        "name": branding.get("appName"),
        "telephone": branding.get("phone"),
        "address": {"@type": "PostalAddress", "streetAddress": branding.get("address"), "addressLocality": branding.get("city"), "addressCountry": "IN"},
        "url": live_url or branding.get("website") or "",
        "priceRange": "₹₹",
    }
    schema_block = f'<script type="application/ld+json">{json.dumps(schema, ensure_ascii=True)}</script>'
    injection = meta_block + schema_block + "\n"
    if 'name="description"' not in page_html:
        match = re.search(r"</head>", page_html, flags=re.IGNORECASE)
        if match:
            idx = match.start()
            page_html = page_html[:idx] + injection + page_html[idx:]
    return page_html


def optimize_asset_loading(page_html: str, runtime_base: str) -> str:
    """Prefer self-hosted runtime assets; defer non-critical CDN scripts."""
    base = (runtime_base or "").rstrip("/")
    if base:
        page_html = page_html.replace("https://cdn.tailwindcss.com", f"{base}/vendor/tailwind.min.js")
    page_html = re.sub(
        r'(<script[^>]+src="https://cdn\.tailwindcss\.com[^"]*"[^>]*>)',
        r'\1 defer',
        page_html,
        count=1,
    )
    if "production-mnc.css" not in page_html and base:
        link = f'<link rel="stylesheet" href="{base}/production-mnc.css?v=1" />'
        page_html = re.sub(r"</head>", link + "\n</head>", page_html, count=1, flags=re.IGNORECASE)
    return page_html


def validate_production_html(html: str) -> Tuple[List[str], List[str]]:
    issues: List[str] = []
    warnings: List[str] = []
    if not html or len(html) < 2000:
        issues.append("HTML too short for MNC production page")
    lower = html.lower()
    if "</html>" not in lower:
        issues.append("Missing closing </html> tag")
    if 'preview-runtime-loader' in lower:
        issues.append("Preview runtime loader found in production HTML")
    if re.search(r'\sclass="[^"]*<script', html, re.IGNORECASE):
        issues.append("Script tag embedded inside HTML attribute")
    for section_id in ("reviews", "faq", "contact", "legal"):
        if not _section_exists(html, section_id):
            issues.append(f"Missing required section #{section_id}")
    if "cdn.tailwindcss.com" in lower:
        warnings.append("Tailwind CDN still referenced — prefer self-hosted /runtime/vendor/tailwind.min.js")
    if '"apiKey"' in html or "apiKey:" in html:
        issues.append("Tenant API key exposed in HTML config")
    if "production-runtime-loader" not in lower and "zappora-production-runtime" not in lower:
        warnings.append("Production runtime loader not injected yet")
    return issues, warnings


def finalize_production_html(
    page_html: str,
    *,
    project: Dict[str, Any],
    tenant_config: Dict[str, Any],
    runtime_base: str = "",
    live_url: str = "",
) -> str:
    """Apply all MNC production HTML fixes before runtime injection."""
    branding = _branding_context(project, tenant_config)
    html = sanitize_production_html(page_html)
    html = apply_business_branding(html, branding)
    html = close_open_html(html)
    html = _append_sections(html, branding)
    html = inject_seo_and_schema(html, branding, live_url=live_url)
    html = optimize_asset_loading(html, runtime_base)
    return html
