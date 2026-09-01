"""Preview console and early access page tests."""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from helpers import wait_for_body, wait_for_title_contains


@pytest.mark.usefixtures("driver")
class TestPreviewAndEarlyAccess:
    def test_preview_console_loads(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/preview.html")
        wait_for_body(self.driver)
        wait_for_title_contains(self.driver, "zappora")

    def test_preview_has_workspace_shell(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/preview.html")
        wait_for_body(self.driver)
        workspace = WebDriverWait(self.driver, 20).until(
            lambda d: d.find_elements(By.CSS_SELECTOR, ".workspace, #app-header, .ide-header")
        )
        assert workspace, "Preview workspace shell missing"

    def test_early_access_page_loads(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/Early-access.html")
        wait_for_body(self.driver)
        assert "zappora" in self.driver.title.lower() or "welcome" in self.driver.title.lower()

    def test_early_access_has_form(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/Early-access.html")
        wait_for_body(self.driver)
        inputs = self.driver.find_elements(By.CSS_SELECTOR, "input, textarea")
        buttons = self.driver.find_elements(By.CSS_SELECTOR, "button, input[type='submit']")
        assert inputs, "Early access form inputs missing"
        assert buttons, "Early access submit button missing"

    def test_auth_callback_page_loads(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/auth/callback.html")
        wait_for_body(self.driver)
        # Callback page should load without server error
        assert self.driver.find_elements(By.TAG_NAME, "body")
