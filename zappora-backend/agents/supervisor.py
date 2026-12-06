"""
Supervisor agent — Claude Opus 4.6 for planning, Claude Sonnet 4.6 for execution.

Planning  (Opus 4.6):  business classification, vertical detection, architecture,
                        IR design, compliance routing.
Execution (Sonnet 4.6): frontend HTML, backend spec, mobile config, QA synthesis.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any, Dict

logger = logging.getLogger(__name__)

# ── System prompts ────────────────────────────────────────────────────────────

PLANNING_SYSTEM = """You are Zappora's senior AI architect. When given a business description,
produce a detailed app architecture specification as a JSON object with these exact fields:
{
  "appName": "string",
  "vertical": "one of: fitness | beauty | food | retail | education | healthcare | business",
  "description": "2-3 sentence description of the app",
  "targetAudience": "who this app is for",
  "features": ["list", "of", "5-8", "key", "features"],
  "pages": ["list", "of", "page", "names"],
  "colorScheme": {"primary": "#hex", "secondary": "#hex", "accent": "#hex"},
  "roles": ["list", "of", "user", "roles"],
  "monetization": "how the business makes money",
  "complianceZone": "A | B | C",
  "planRecommendation": "launch | growth | scale"
}
Return ONLY valid JSON. No markdown, no explanation, no code fences."""

EXECUTION_SYSTEM = """You are Zappora's senior frontend engineer. 
Given an app specification JSON, generate a complete, production-quality single-page HTML app.
Requirements:
- Full HTML5 document with <!DOCTYPE html>
- Tailwind CSS via CDN for styling
- Mobile-first responsive design
- Brand colors from the spec
- Navigation with all pages listed in the spec
- Hero section with app name and tagline
- Features section with icons
- Pricing/CTA section
- Footer with links
- Professional, modern aesthetic appropriate for the vertical
- Keep it compact (aim for under 50 KB): prefer Tailwind utility classes over long custom CSS,
  and avoid repeating large blocks. The document must always be complete and end with </html>.
Return ONLY the complete HTML document starting with <!DOCTYPE html>."""

# Sonnet 4.6 output budget for the preview page. 16k tokens truncated typical pages
# mid-document (no </html>), which forced the generic template fallback.
EXECUTION_MAX_TOKENS = 32000


def run_supervisor(prompt: str, user_id: str, project_id: str) -> Dict[str, Any]:
    """
    Two-stage AI generation:
    Stage 1 — Opus 4.6 plans the architecture
    Stage 2 — Sonnet 4.6 generates the frontend
    Returns dict with jobId, appSpec, and preview HTML.
    """
    from services.bedrock_converse import converse_planning, converse_execution, extract_html, extract_json

    job_id = f'job_{uuid.uuid4().hex[:12]}'
    result: Dict[str, Any] = {
        'jobId': job_id,
        'messageId': job_id,
        'status': 'processing',
    }

    # ── Stage 1: Opus 4.6 — Planning ─────────────────────────────────────────
    logger.info('[%s] Stage 1: Opus 4.6 planning for prompt: %s...', job_id, prompt[:60])
    spec: Dict[str, Any] = {}
    try:
        raw_spec = converse_planning(
            prompt,
            system=PLANNING_SYSTEM,
            max_tokens=4096,
            temperature=0.3,
        )
        spec_json = extract_json(raw_spec)
        spec = json.loads(spec_json)
        logger.info('[%s] Planning complete: vertical=%s appName=%s',
                    job_id, spec.get('vertical'), spec.get('appName'))
    except Exception as exc:
        logger.warning('[%s] Planning stage failed (%s), using defaults', job_id, exc)
        spec = {
            'appName': _infer_app_name(prompt),
            'vertical': _infer_vertical(prompt),
            'description': prompt[:200],
            'features': ['Booking', 'Payments', 'Dashboard', 'Analytics', 'Mobile App'],
            'pages': ['Home', 'Services', 'Pricing', 'About', 'Contact'],
            'colorScheme': {'primary': '#6366f1', 'secondary': '#8b5cf6', 'accent': '#f59e0b'},
            'roles': ['admin', 'staff', 'customer'],
            'complianceZone': 'A',
            'planRecommendation': 'launch',
        }

    result['appSpec'] = spec
    result['vertical'] = spec.get('vertical', 'business')
    result['appName'] = spec.get('appName', 'My App')
    result['features'] = spec.get('features', [])
    result['planRecommendation'] = spec.get('planRecommendation', 'launch')
    result['complianceZone'] = spec.get('complianceZone', 'A')

    # ── Stage 2: Sonnet 4.6 — Frontend Generation ────────────────────────────
    logger.info('[%s] Stage 2: Sonnet 4.6 generating frontend...', job_id)
    try:
        execution_prompt = (
            f"App specification:\n{json.dumps(spec, indent=2)}\n\n"
            f"Original business description: {prompt}\n\n"
            f"Generate the complete production HTML app."
        )
        raw_html = converse_execution(
            execution_prompt,
            system=EXECUTION_SYSTEM,
            max_tokens=EXECUTION_MAX_TOKENS,
            temperature=0.45,
        )
        html = extract_html(raw_html)
        result['previewHtml'] = html
        result['preview'] = {'html': html, 'generated': True}
        logger.info('[%s] Frontend generation complete: %d chars', job_id, len(html))
    except Exception as exc:
        logger.warning('[%s] Execution stage failed (%s)', job_id, exc)
        result['preview'] = {'html': '', 'generated': False, 'error': str(exc)}

    return result


def _infer_vertical(prompt: str) -> str:
    lower = prompt.lower()
    if any(w in lower for w in ['gym', 'fitness', 'yoga', 'workout', 'trainer']):
        return 'fitness'
    if any(w in lower for w in ['salon', 'spa', 'beauty', 'hair', 'nail']):
        return 'beauty'
    if any(w in lower for w in ['restaurant', 'food', 'cafe', 'delivery', 'menu']):
        return 'food'
    if any(w in lower for w in ['shop', 'store', 'retail', 'ecommerce', 'product']):
        return 'retail'
    if any(w in lower for w in ['school', 'tutor', 'course', 'education', 'learn']):
        return 'education'
    if any(w in lower for w in ['clinic', 'doctor', 'health', 'medical', 'hospital']):
        return 'healthcare'
    return 'business'


def _infer_app_name(prompt: str) -> str:
    words = prompt.strip().split()
    if len(words) >= 2:
        return ' '.join(w.capitalize() for w in words[:2]) + ' App'
    return 'My App'
