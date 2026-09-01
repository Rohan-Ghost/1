"""SEO, security, and performance baseline tests."""
import pytest
from selenium.webdriver.common.by import By

from helpers import get_meta_content, get_response, wait_for_body


@pytest.mark.usefixtures("driver")
class TestSeoSecurity:
    def test_https_enforced(self, zappora_base_url):
        resp = get_response(zappora_base_url, allow_redirects=True)
        assert resp.url.startswith("https://"), f"Site not served over HTTPS: {resp.url}"

    def test_home_meta_description(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        desc = get_meta_content(self.driver, "description")
        assert desc, "Meta description missing on homepage"
        assert "zappora" in desc.lower()

    def test_viewport_meta_mobile_ready(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        viewport = get_meta_content(self.driver, "viewport")
        assert "width=device-width" in viewport

    def test_canonical_link(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        canonical = self.driver.find_elements(By.CSS_SELECTOR, 'link[rel="canonical"]')
        assert canonical, "Canonical link missing"
        href = canonical[0].get_attribute("href") or ""
        assert "zappora" in href.lower()

    def test_no_mixed_content_on_home(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        insecure = self.driver.execute_script("""
            return Array.from(document.querySelectorAll('[src],[href]'))
                .map(el => el.src || el.href)
                .filter(u => u && u.startsWith('http://') && !u.includes('localhost'));
        """)
        assert not insecure, f"Mixed content detected: {insecure[:5]}"

    def test_homepage_response_time(self, zappora_home_url):
        import time
        start = time.time()
        resp = get_response(zappora_home_url)
        elapsed = time.time() - start
        assert resp.status_code == 200
        assert elapsed < 10, f"Homepage took {elapsed:.1f}s (threshold: 10s)"

    def test_security_headers_present(self, zappora_base_url):
        resp = get_response(zappora_base_url)
        headers = {k.lower(): v for k, v in resp.headers.items()}
        # Amplify/CloudFront should set some security headers
        has_security = any(h in headers for h in [
            "strict-transport-security", "x-content-type-options",
            "x-frame-options", "content-security-policy", "x-xss-protection"
        ])
        assert has_security, f"No common security headers found. Got: {list(headers.keys())[:10]}"
