"""Backend API health and availability tests (no browser required)."""
import pytest
from helpers import API_BASE, BASE_URL, PREVIEW_API, assert_status_ok, get_response, url


class TestApiHealth:
    def test_production_site_reachable(self):
        resp = get_response(BASE_URL)
        assert resp.status_code == 200

    def test_home_page_reachable(self):
        resp = get_response(url("/home"))
        assert resp.status_code == 200

    def test_pricing_page_reachable(self):
        resp = get_response(url("/deploy/deploy.html"))
        assert resp.status_code == 200

    def test_preview_page_reachable(self):
        resp = get_response(url("/preview.html"))
        assert resp.status_code == 200

    def test_early_access_page_reachable(self):
        resp = get_response(url("/Early-access.html"))
        assert resp.status_code == 200

    def test_auth_callback_page_reachable(self):
        resp = get_response(url("/auth/callback.html"))
        assert resp.status_code == 200

    def test_login_page_reachable(self):
        resp = get_response(url("/login"))
        assert resp.status_code == 200
        assert "loginPanel" in resp.text or "Welcome Back" in resp.text

    def test_signup_route_reachable(self):
        resp = get_response(url("/signup"))
        assert resp.status_code == 200

    def test_api_gateway_responds(self):
        resp = get_response(API_BASE, allow_redirects=True)
        # API root may return 404 for unmapped routes but gateway must be alive
        assert resp.status_code < 500, f"API gateway error: {resp.status_code}"

    def test_preview_api_gateway_responds(self):
        resp = get_response(PREVIEW_API, allow_redirects=True)
        assert resp.status_code < 500, f"Preview API error: {resp.status_code}"

    def test_plans_endpoint_or_fallback(self):
        """Plans API should respond (200 or 401/403, not 5xx)."""
        resp = get_response(f"{API_BASE}/api/v1/plans", allow_redirects=True)
        assert resp.status_code < 500, f"Plans endpoint server error: {resp.status_code}"

    def test_cors_origin_header_on_api(self):
        resp = get_response(
            f"{API_BASE}/api/v1/plans",
            allow_redirects=True,
        )
        # OPTIONS preflight check
        import requests
        options = requests.options(
            f"{API_BASE}/api/v1/plans",
            headers={"Origin": BASE_URL, "Access-Control-Request-Method": "GET"},
            timeout=15,
        )
        assert options.status_code < 500

    def test_aws_config_js_served(self):
        resp = get_response(url("/config/aws-production.js"))
        assert resp.status_code == 200
        assert "ZapporaAWSConfig" in resp.text
        assert "umb7hbo965" in resp.text

    def test_dashboard_page_served(self):
        resp = get_response(url("/dashboard/dashboard.html"))
        assert resp.status_code == 200
        assert "dashboard" in resp.text.lower()
