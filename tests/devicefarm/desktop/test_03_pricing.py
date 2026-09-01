"""Pricing / deploy page production tests."""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from helpers import wait_for_body, wait_for_title_contains


@pytest.mark.usefixtures("driver")
class TestPricingPage:
    def test_pricing_page_loads(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/deploy/deploy.html")
        wait_for_body(self.driver)
        wait_for_title_contains(self.driver, "pricing")

    def test_pricing_root_renders(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/deploy/deploy.html")
        wait_for_body(self.driver)
        root = WebDriverWait(self.driver, 30).until(
            lambda d: d.find_element(By.ID, "pricing-root")
        )
        assert root.is_displayed()

    def test_pricing_meta_description(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/deploy/deploy.html")
        wait_for_body(self.driver)
        meta = self.driver.find_elements(By.CSS_SELECTOR, 'meta[name="description"]')
        assert meta, "Pricing meta description missing"
        content = meta[0].get_attribute("content") or ""
        assert "zappora" in content.lower()
        assert "plan" in content.lower() or "pricing" in content.lower()

    def test_pricing_has_footer(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/deploy/deploy.html")
        wait_for_body(self.driver)
        footer = self.driver.find_element(By.CSS_SELECTOR, "footer.site-footer, footer")
        assert footer.is_displayed()
        assert "zappora" in footer.text.lower()

    def test_pricing_schema_json_ld(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/deploy/deploy.html")
        wait_for_body(self.driver)
        scripts = self.driver.find_elements(By.CSS_SELECTOR, 'script[type="application/ld+json"]')
        assert scripts, "JSON-LD schema missing on pricing page"
        import json
        data = json.loads(scripts[0].get_attribute("innerHTML"))
        assert data.get("@type") == "Product"
        offers = data.get("offers", [])
        plan_names = {o.get("name", "").lower() for o in offers}
        assert "launch" in plan_names
        assert "growth" in plan_names
        assert "scale" in plan_names

    def test_razorpay_key_injected(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/deploy/deploy.html")
        wait_for_body(self.driver)
        key = self.driver.execute_script("return window.ZAPPORA_RAZORPAY_KEY_ID || ''")
        assert key.startswith("rzp_"), f"Razorpay key not injected: {key}"

    def test_aws_config_loaded(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/deploy/deploy.html")
        wait_for_body(self.driver)
        WebDriverWait(self.driver, 20).until(
            lambda d: d.execute_script("return typeof window.ZapporaAWSConfig !== 'undefined'")
        )
        api_url = self.driver.execute_script("return window.ZapporaAWSConfig.getApiUrl()")
        assert "execute-api" in api_url
        assert "amazonaws.com" in api_url
