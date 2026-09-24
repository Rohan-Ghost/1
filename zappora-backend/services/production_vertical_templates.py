"""Industry-grade marketing page templates per Zappora vertical — deterministic MNC UI."""

from __future__ import annotations

import json
import re
from html import escape
from typing import Any, Dict, List, Tuple


def _normalize_vertical_key(category: str, vertical: str = "") -> str:
    text = f"{category} {vertical}".lower()
    if any(x in text for x in ("beauty", "salon", "spa", "wellness")):
        return "beauty"
    if any(x in text for x in ("fitness", "gym", "yoga", "crossfit")):
        return "fitness"
    if any(x in text for x in ("food", "restaurant", "cafe", "kitchen", "bakery")):
        return "food"
    if any(x in text for x in ("retail", "shop", "store", "commerce")):
        return "retail"
    if any(x in text for x in ("education", "school", "academy", "coaching", "course")):
        return "education"
    if any(x in text for x in ("field", "plumber", "hvac", "technician", "repair")):
        return "field"
    if any(x in text for x in ("real estate", "property", "realtor", "rera")):
        return "real_estate"
    if any(x in text for x in ("consult", "professional", "agency", "b2b", "business")):
        return "business"
    return "business"


def _vertical_pack(key: str) -> Dict[str, Any]:
    packs: Dict[str, Dict[str, Any]] = {
        "beauty": {
            "schema": "BeautySalon",
            "tagline": "Premium beauty & wellness",
            "hero": "Book your glow-up in minutes",
            "book_cta": "Book appointment",
            "services_title": "Our services",
            "services": [
                ("Signature haircut & style", 899, "45 min"),
                ("Keratin smoothing treatment", 3499, "120 min"),
                ("Bridal makeup trial", 2499, "90 min"),
                ("Luxury spa facial", 1799, "60 min"),
                ("Manicure & gel finish", 699, "40 min"),
                ("Hair colour & highlights", 2199, "90 min"),
            ],
            "about": "We combine expert stylists, hygienic protocols, and premium products to deliver consistent results for every client.",
            "tiers": [
                ("Glow Starter", "999", "Per visit", ["Haircut & blow dry", "Basic facial", "Online booking"]),
                ("Radiance Pro", "2,499", "/month", ["2 premium services", "Priority slots", "10% retail off"]),
                ("Bridal Elite", "24,999", "/package", ["Pre-wedding trials", "Bridal hair & makeup", "Dedicated stylist"]),
            ],
        },
        "fitness": {
            "schema": "SportsActivityLocation",
            "tagline": "Train smarter. Live stronger.",
            "hero": "Your fitness journey starts here",
            "book_cta": "Book a session",
            "services_title": "Classes & programs",
            "services": [
                ("Personal training (1:1)", 1499, "60 min"),
                ("HIIT group class", 499, "45 min"),
                ("Yoga & mobility", 399, "60 min"),
                ("Strength fundamentals", 599, "50 min"),
                ("Nutrition consult", 999, "30 min"),
                ("Monthly membership", 2499, "Unlimited"),
            ],
            "about": "State-of-the-art equipment, certified coaches, and flexible schedules designed for Indian lifestyles.",
            "tiers": [
                ("Starter", "999", "/month", ["Gym access", "2 group classes", "UPI payments"]),
                ("Pro", "2,499", "/month", ["Unlimited classes", "PT discount", "GST invoice"]),
                ("Elite", "5,999", "/quarter", ["Multi-branch", "Dedicated coach", "Recovery lounge"]),
            ],
        },
        "food": {
            "schema": "Restaurant",
            "tagline": "Fresh flavours. Memorable dining.",
            "hero": "Reserve your table or order ahead",
            "book_cta": "Reserve table",
            "services_title": "Menu highlights",
            "services": [
                ("Chef's tasting platter", 1299, "For 2"),
                ("Signature biryani bowl", 449, "Main"),
                ("Artisan pizza", 399, "12 inch"),
                ("Weekend brunch set", 799, "Per person"),
                ("Family feast combo", 1999, "Serves 4"),
                ("Dessert trio", 299, "Sweet"),
            ],
            "about": "Farm-to-table ingredients, FSSAI-compliant kitchen, and seamless dine-in or takeaway experiences.",
            "tiers": [
                ("Dine Club", "499", "/month", ["5% off bills", "Priority seating", "Birthday treat"]),
                ("Foodie Pro", "999", "/month", ["10% off", "Free starter monthly", "Early menu access"]),
                ("Family Pass", "2,499", "/quarter", ["15% off", "Kids eat free Sundays", "Private events"]),
            ],
        },
        "retail": {
            "schema": "Store",
            "tagline": "Curated products. Trusted quality.",
            "hero": "Shop the latest collection online",
            "book_cta": "Shop now",
            "services_title": "Featured products",
            "services": [
                ("Essentials bundle", 1499, "Kit"),
                ("Premium collection", 2999, "Limited"),
                ("Seasonal bestseller", 899, "Trending"),
                ("Gift hamper", 1999, "Custom"),
                ("Accessories pack", 699, "Add-on"),
                ("Membership box", 2499, "/month"),
            ],
            "about": "Omnichannel retail with secure checkout, fast delivery, and easy returns across India.",
            "tiers": [
                ("Shopper", "Free", "", ["Earn points", "Exclusive drops", "Email offers"]),
                ("Plus", "299", "/year", ["Free shipping", "Early access", "Double points"]),
                ("VIP", "999", "/year", ["Priority support", "Private sales", "Gift wrapping"]),
            ],
        },
        "education": {
            "schema": "EducationalOrganization",
            "tagline": "Learn. Grow. Succeed.",
            "hero": "Enrol in the next batch today",
            "book_cta": "Enrol now",
            "services_title": "Courses & batches",
            "services": [
                ("Foundation batch", 9999, "12 weeks"),
                ("Advanced mastery", 14999, "16 weeks"),
                ("Crash course", 4999, "4 weeks"),
                ("1:1 mentorship", 2499, "/session"),
                ("Mock test series", 1999, "Package"),
                ("Weekend workshop", 1499, "2 days"),
            ],
            "about": "Expert faculty, structured curriculum, and outcome-focused learning for students and professionals.",
            "tiers": [
                ("Basic", "4,999", "/course", ["Live classes", "Recordings", "Doubt sessions"]),
                ("Pro", "9,999", "/course", ["Mentor access", "Placement prep", "Certificates"]),
                ("Elite", "19,999", "/course", ["1:1 coaching", "Interview prep", "Alumni network"]),
            ],
        },
        "field": {
            "schema": "HomeAndConstructionBusiness",
            "tagline": "Expert service at your doorstep",
            "hero": "Book a certified technician",
            "book_cta": "Book service",
            "services_title": "Popular services",
            "services": [
                ("AC service & gas refill", 899, "90 min"),
                ("Plumbing emergency", 699, "Visit"),
                ("Electrical safety check", 599, "60 min"),
                ("Appliance repair", 799, "Per job"),
                ("Deep cleaning", 2499, "3 BHK"),
                ("AMC annual plan", 4999, "/year"),
            ],
            "about": "Background-verified technicians, transparent pricing, and real-time job tracking for peace of mind.",
            "tiers": [
                ("Pay per visit", "From ₹499", "", ["UPI on completion", "90-day warranty", "WhatsApp updates"]),
                ("Home Care", "1,999", "/year", ["2 free visits", "Priority dispatch", "10% off parts"]),
                ("Business AMC", "9,999", "/year", ["Unlimited calls", "Dedicated manager", "SLA support"]),
            ],
        },
        "real_estate": {
            "schema": "RealEstateAgent",
            "tagline": "Find your perfect space",
            "hero": "Schedule a site visit",
            "book_cta": "Book site visit",
            "services_title": "Featured listings",
            "services": [
                ("2 BHK premium apartment", 8500000, "Ready"),
                ("3 BHK gated community", 12500000, "Under construction"),
                ("Commercial office space", 45000, "/sq ft"),
                ("Plot — prime location", 3200000, "Clear title"),
                ("Luxury villa", 28500000, "Gated"),
                ("Rental — furnished 2 BHK", 35000, "/month"),
            ],
            "about": "RERA-compliant listings, verified documentation, and end-to-end support from enquiry to handover.",
            "tiers": [
                ("Buyer assist", "Free", "", ["Site visits", "Loan guidance", "Legal check"]),
                ("Premium search", "4,999", "", ["Dedicated agent", "Virtual tours", "Negotiation support"]),
                ("Investor club", "14,999", "/year", ["Early launches", "Portfolio review", "Exclusive deals"]),
            ],
        },
        "business": {
            "schema": "ProfessionalService",
            "tagline": "Professional services you can trust",
            "hero": "Book a consultation",
            "book_cta": "Book meeting",
            "services_title": "Our offerings",
            "services": [
                ("Strategy consultation", 4999, "60 min"),
                ("Implementation sprint", 24999, "2 weeks"),
                ("Managed retainer", 49999, "/month"),
                ("Audit & compliance review", 14999, "Fixed"),
                ("Workshop facilitation", 9999, "Half day"),
                ("Onboarding package", 19999, "Starter"),
            ],
            "about": "Experienced consultants delivering measurable outcomes with transparent SLAs and secure client portals.",
            "tiers": [
                ("Starter", "9,999", "/project", ["Discovery call", "Written proposal", "Email support"]),
                ("Growth", "29,999", "/month", ["Dedicated team", "Weekly sync", "Analytics dashboard"]),
                ("Enterprise", "Custom", "", ["SLA", "API integration", "White-label portal"]),
            ],
        },
    }
    return packs.get(key, packs["business"])


def needs_industry_template(html: str) -> Tuple[bool, List[str]]:
    """Return True only when HTML is critically broken — preserve creative Bedrock output."""
    reasons: List[str] = []
    if not html or len(html) < 1800:
        reasons.append("html_too_short")
    lower = (html or "").lower()
    if "<html" not in lower or "</html>" not in lower:
        reasons.append("invalid_document")
    if len(html or "") < 3500 and 'id="services"' not in lower and "services" not in lower:
        reasons.append("missing_services")
    if "{{" in (html or "") and "}}" in (html or ""):
        reasons.append("mustache_placeholders")
    if "your dashboard" in lower and ("monthly revenue" in lower or "today's bookings" in lower):
        reasons.append("dashboard_on_marketing_page")
    if 'data-zp-region="dashboard"' in lower or "data-zp-region='dashboard'" in lower:
        reasons.append("dashboard_region")
    return bool(reasons), reasons


def build_vertical_marketing_page(branding: Dict[str, Any]) -> str:
    """Full industry-grade marketing HTML for any supported vertical."""
    app = escape(branding.get("appName") or "Business")
    brand = branding.get("brandColor") or "#7c3aed"
    city = escape(branding.get("city") or "India")
    phone = escape(branding.get("phone") or "")
    address = escape(branding.get("address") or f"{city}, India")
    email = escape(branding.get("email") or "hello@business.in")
    wa = branding.get("whatsapp") or ""
    wa_link = f"https://wa.me/91{wa}" if wa else "#contact"
    tel_href = re.sub(r"[^\d+]", "", branding.get("phone") or "")

    vkey = _normalize_vertical_key(
        str(branding.get("category") or ""),
        str(branding.get("vertical") or ""),
    )
    pack = _vertical_pack(vkey)

    services_html = ""
    for idx, (name, price, meta) in enumerate(pack["services"]):
        price_label = f"₹{price:,}" if isinstance(price, int) else escape(str(price))
        services_html += f"""
        <article class="group rounded-2xl border border-white/10 bg-white/5 p-6 backdrop-blur hover:bg-white/10 transition">
          <div class="flex justify-between items-start gap-4">
            <h3 class="font-semibold text-lg text-white">{escape(name)}</h3>
            <span class="text-sm font-bold text-violet-300 shrink-0">{price_label}</span>
          </div>
          <p class="text-sm text-slate-400 mt-2">{escape(meta)}</p>
          <button type="button" data-zp-action="book" class="mt-4 text-sm font-semibold text-violet-300 hover:text-white">Book →</button>
        </article>"""

    pricing_html = ""
    plan_ids = ("starter", "pro", "enterprise")
    for i, (name, price, period, feats) in enumerate(pack["tiers"]):
        pid = plan_ids[i] if i < len(plan_ids) else "pro"
        popular = i == 1
        border = f'border-2 border-[{brand}] shadow-xl shadow-violet-900/20' if popular else "border border-white/10"
        badge = f'<span class="absolute -top-3 left-1/2 -translate-x-1/2 px-3 py-1 text-xs font-bold rounded-full text-white" style="background:{brand}">Most popular</span>' if popular else ""
        feats_html = "".join(f'<li class="flex gap-2 text-sm text-slate-300"><span class="text-emerald-400">✓</span>{escape(f)}</li>' for f in feats)
        pricing_html += f"""
        <article class="relative rounded-2xl {border} bg-slate-900/60 p-8 flex flex-col">
          {badge}
          <h3 class="text-xl font-bold text-white">{escape(name)}</h3>
          <p class="mt-4 text-4xl font-bold text-white">₹{escape(price)}<span class="text-base font-normal text-slate-400">{escape(period)}</span></p>
          <ul class="mt-6 space-y-2 flex-1">{feats_html}</ul>
          <button type="button" data-zp-plan-id="{pid}" data-zp-action="plan-select" class="mt-8 w-full py-3 rounded-xl font-semibold text-white" style="background:{brand}">Choose plan</button>
        </article>"""

    schema = {
        "@context": "https://schema.org",
        "@type": pack["schema"],
        "name": branding.get("appName"),
        "telephone": branding.get("phone"),
        "address": {"@type": "PostalAddress", "addressLocality": branding.get("city"), "addressCountry": "IN"},
        "priceRange": "₹₹",
    }

    phone_nav = (
        f'<a href="tel:{tel_href}" class="hidden md:inline text-sm text-slate-300 hover:text-white">{phone}</a>'
        if phone
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{app} — {escape(pack["tagline"])}</title>
  <meta name="description" content="{app} — {escape(pack["tagline"])} in {city}. Book online with secure payments." />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400;0,9..40,600;0,9..40,700;1,9..40,400&family=Fraunces:opsz,wght@9..144,600;9..144,700&display=swap" rel="stylesheet" />
  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {{
      theme: {{
        extend: {{
          fontFamily: {{ sans: ['DM Sans', 'system-ui', 'sans-serif'], display: ['Fraunces', 'serif'] }},
          colors: {{ brand: '{brand}' }}
        }}
      }}
    }};
  </script>
  <script type="application/ld+json">{json.dumps(schema, ensure_ascii=True)}</script>
</head>
<body class="bg-slate-950 text-slate-100 font-sans antialiased">
  <header class="sticky top-0 z-50 border-b border-white/10 bg-slate-950/80 backdrop-blur-lg" role="banner">
    <div class="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between gap-4">
      <a href="#" class="font-display text-xl font-bold text-white">{app}</a>
      <nav class="hidden md:flex items-center gap-6 text-sm text-slate-300" aria-label="Main">
        <a href="#services" class="hover:text-white">Services</a>
        <a href="#pricing" class="hover:text-white">Pricing</a>
        <a href="#about" class="hover:text-white">About</a>
        <a href="#contact" class="hover:text-white">Contact</a>
      </nav>
      <div class="flex items-center gap-3">
        {phone_nav}
        <button type="button" data-zp-action="login" class="text-sm font-semibold text-slate-300 hover:text-white px-3 py-2">Log in</button>
        <button type="button" data-zp-action="book" class="text-sm font-semibold text-white px-4 py-2 rounded-full" style="background:{brand}">{escape(pack["book_cta"])}</button>
      </div>
    </div>
  </header>

  <section id="hero" class="relative overflow-hidden py-20 md:py-28 px-4">
    <div class="absolute inset-0 bg-gradient-to-br from-violet-950/80 via-slate-950 to-slate-950"></div>
    <div class="absolute top-20 right-0 w-96 h-96 rounded-full bg-violet-600/20 blur-3xl"></div>
    <div class="relative max-w-6xl mx-auto grid md:grid-cols-2 gap-12 items-center">
      <div>
        <p class="text-violet-300 font-semibold text-sm uppercase tracking-widest mb-4">{escape(pack["tagline"])}</p>
        <h1 class="font-display text-4xl md:text-5xl lg:text-6xl font-bold text-white leading-tight">{escape(pack["hero"])}</h1>
        <p class="mt-6 text-lg text-slate-300 max-w-lg">Welcome to <strong class="text-white">{app}</strong> in {city}. Trusted by local customers — book online, pay securely with UPI &amp; cards via Razorpay.</p>
        <div class="mt-8 flex flex-wrap gap-4">
          <button type="button" data-zp-action="book" class="px-6 py-3 rounded-xl font-semibold text-white shadow-lg" style="background:{brand}">{escape(pack["book_cta"])}</button>
          <button type="button" data-zp-action="signup" class="px-6 py-3 rounded-xl font-semibold border border-white/20 text-white hover:bg-white/5">Create account</button>
        </div>
        <p class="mt-6 text-xs text-slate-500">GST-inclusive pricing · Secure checkout · WhatsApp support</p>
      </div>
      <div class="rounded-3xl border border-white/10 bg-gradient-to-br from-violet-900/40 to-slate-900/60 p-8 shadow-2xl">
        <p class="text-sm text-violet-200 font-semibold mb-4">Why {app}?</p>
        <ul class="space-y-3 text-slate-300 text-sm">
          <li class="flex gap-2"><span class="text-emerald-400">✓</span> Instant online booking &amp; confirmations</li>
          <li class="flex gap-2"><span class="text-emerald-400">✓</span> Expert team with verified reviews</li>
          <li class="flex gap-2"><span class="text-emerald-400">✓</span> Flexible rescheduling — 4hr policy</li>
          <li class="flex gap-2"><span class="text-emerald-400">✓</span> Membership plans with exclusive perks</li>
        </ul>
      </div>
    </div>
  </section>

  <section id="services" class="py-20 px-4 bg-slate-900/50">
    <div class="max-w-6xl mx-auto">
      <div class="text-center mb-12">
        <h2 class="font-display text-3xl md:text-4xl font-bold text-white">{escape(pack["services_title"])}</h2>
        <p class="text-slate-400 mt-3">Transparent ₹ pricing · Professional service</p>
      </div>
      <div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">{services_html}</div>
    </div>
  </section>

  <section id="about" class="py-20 px-4">
    <div class="max-w-4xl mx-auto text-center">
      <h2 class="font-display text-3xl font-bold text-white mb-6">About {app}</h2>
      <p class="text-lg text-slate-300 leading-relaxed">{escape(pack["about"])} Serving {city} and surrounding communities with a commitment to excellence.</p>
    </div>
  </section>

  <section id="pricing" class="py-20 px-4 bg-slate-900/50">
    <div class="max-w-6xl mx-auto">
      <h2 class="font-display text-3xl md:text-4xl font-bold text-white text-center mb-12">Plans &amp; memberships</h2>
      <div class="grid md:grid-cols-3 gap-8">{pricing_html}</div>
    </div>
  </section>

  <section id="reviews" class="py-20 px-4">
    <div class="max-w-6xl mx-auto">
      <h2 class="font-display text-3xl font-bold text-white mb-10 text-center">What clients say</h2>
      <div class="grid md:grid-cols-3 gap-6">
        <article class="rounded-2xl border border-white/10 p-6 bg-white/5"><p class="text-slate-300">"Seamless booking and excellent service every time."</p><p class="mt-4 text-violet-300 font-semibold">★★★★★ — Verified client</p></article>
        <article class="rounded-2xl border border-white/10 p-6 bg-white/5"><p class="text-slate-300">"Best experience in {city}. Highly recommend {app}."</p><p class="mt-4 text-violet-300 font-semibold">★★★★★ — Verified client</p></article>
        <article class="rounded-2xl border border-white/10 p-6 bg-white/5"><p class="text-slate-300">"Professional team, fair pricing, and great results."</p><p class="mt-4 text-violet-300 font-semibold">★★★★★ — Verified client</p></article>
      </div>
    </div>
  </section>

  <section id="faq" class="py-20 px-4 bg-slate-900/50">
    <div class="max-w-3xl mx-auto">
      <h2 class="font-display text-3xl font-bold text-white mb-8 text-center">FAQ</h2>
      <details class="mb-4 rounded-xl border border-white/10 p-4 bg-slate-950/50"><summary class="font-semibold cursor-pointer">How do I book?</summary><p class="mt-2 text-slate-400">Click {escape(pack["book_cta"])}, pick a service and time, and pay a small deposit to confirm.</p></details>
      <details class="mb-4 rounded-xl border border-white/10 p-4 bg-slate-950/50"><summary class="font-semibold cursor-pointer">What payment methods are accepted?</summary><p class="mt-2 text-slate-400">UPI, cards, and net banking via Razorpay — all secured with industry-standard encryption.</p></details>
      <details class="mb-4 rounded-xl border border-white/10 p-4 bg-slate-950/50"><summary class="font-semibold cursor-pointer">Cancellation policy?</summary><p class="mt-2 text-slate-400">Reschedule or cancel up to 4 hours before your slot at no charge.</p></details>
    </div>
  </section>

  <section id="contact" class="py-20 px-4">
    <div class="max-w-4xl mx-auto text-center">
      <h2 class="font-display text-3xl font-bold text-white mb-4">Visit {app}</h2>
      <p class="text-slate-400 mb-2">{address}</p>
      {"<p class='mb-6'><a href='tel:" + tel_href + "' class='text-violet-300 hover:underline'>" + phone + "</a></p>" if phone else ""}
      <p class="mb-8"><a href="mailto:{email}" class="text-violet-300 hover:underline">{email}</a></p>
      <div class="flex flex-wrap justify-center gap-4">
        <a href="{wa_link}" target="_blank" rel="noopener" class="px-6 py-3 rounded-xl bg-green-600 text-white font-semibold">WhatsApp</a>
        <button type="button" data-zp-action="book" class="px-6 py-3 rounded-xl font-semibold text-white" style="background:{brand}">{escape(pack["book_cta"])}</button>
      </div>
    </div>
  </section>

  <footer id="legal" class="py-12 px-4 border-t border-white/10 text-sm text-slate-500">
    <div class="max-w-6xl mx-auto flex flex-col md:flex-row justify-between gap-6">
      <div><strong class="text-white">{app}</strong><p class="mt-2">© 2026 {app}. All rights reserved.</p></div>
      <div class="flex gap-6"><a href="#legal" class="hover:text-white">Privacy</a><a href="#legal" class="hover:text-white">Terms</a><a href="#legal" class="hover:text-white">Refunds</a></div>
    </div>
  </footer>
</body>
</html>"""
