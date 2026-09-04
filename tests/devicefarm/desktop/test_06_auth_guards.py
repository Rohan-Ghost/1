"""Auth guard and protected route tests."""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from helpers import wait_for_body, wait_for_title_contains


@pytest.mark.usefixtures("driver")
class TestAuthGuards:
    def test_dashboard_redirects_unauthenticated(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/dashboard/dashboard.html")
        wait_for_body(self.driver)
        WebDriverWait(self.driver, 30).until(
            lambda d: "/login" in d.current_url
                or "auth=required" in d.current_url
                or "/home" in d.current_url
                or "cognito" in d.current_url.lower()
        )
        current = self.driver.current_url.lower()
        assert (
            "/login" in current
            or "auth=required" in current
            or "/home" in current
            or "cognito" in current
        ), f"Dashboard did not redirect unauthenticated user: {current}"

    def test_generate_requires_auth_prompt(self, zappora_home_url):
        """Clicking Generate without login should show auth prompt."""
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        # Fill form
        prompt = self.driver.find_element(By.ID, "zp-prompt")
        prompt.send_keys("A fitness tracking app for personal trainers")
        appname = self.driver.find_element(By.ID, "zp-appname")
        appname.send_keys("TestFit App")
        # Click generate
        btn = self.driver.find_element(By.XPATH, "//button[contains(text(),'Generate')]")
        btn.click()
        # Should open login modal or show toast
        WebDriverWait(self.driver, 15).until(
            lambda d: (
                d.find_elements(By.ID, "loginModal") and
                "hidden" not in (d.find_element(By.ID, "loginModal").get_attribute("class") or "")
            ) or d.find_elements(By.ID, "authToast")
        )

    def test_login_page_loads(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/login")
        wait_for_body(self.driver)
        WebDriverWait(self.driver, 15).until(
            EC.visibility_of_element_located((By.ID, "loginPanel"))
        )
        assert "welcome back" in self.driver.find_element(By.ID, "loginPanel").text.lower()

    def test_login_modal_can_open(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        self.driver.execute_script("if(typeof openModal==='function') openModal('loginModal');")
        WebDriverWait(self.driver, 10).until(
            lambda d: d.find_element(By.ID, "loginModal").is_displayed()
        )
        modal = self.driver.find_element(By.ID, "loginModal")
        assert "welcome back" in modal.text.lower()

    def test_signup_modal_can_open(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        self.driver.execute_script("if(typeof openModal==='function') openModal('signupModal');")
        WebDriverWait(self.driver, 10).until(
            lambda d: d.find_element(By.ID, "signupModal").is_displayed()
        )
        modal = self.driver.find_element(By.ID, "signupModal")
        assert "create" in modal.text.lower()

    def test_cognito_config_available(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        WebDriverWait(self.driver, 20).until(
            lambda d: d.execute_script("return typeof window.AuthService !== 'undefined'")
        )
        pool_id = self.driver.execute_script(
            "return window.AuthService?.config?.userPoolId || window.ZapporaAWSConfig?.cognito?.userPoolId || ''"
        )
        assert "us-east-1" in pool_id or pool_id, "Cognito user pool not configured"
