"""Production homepage tests for zappora.co."""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from helpers import scroll_to_element, wait_for_body, wait_for_title_contains


@pytest.mark.usefixtures("driver")
class TestHomepage:
    def test_homepage_loads_with_correct_title(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_title_contains(self.driver, "zappora")
        assert "professional app" in self.driver.title.lower() or "zappora" in self.driver.title.lower()

    def test_root_redirects_to_home(self, zappora_base_url):
        self.driver.get(zappora_base_url)
        WebDriverWait(self.driver, 30).until(lambda d: "/home" in d.current_url)
        assert "/home" in self.driver.current_url

    def test_hero_headline_present(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        h1 = self.driver.find_elements(By.TAG_NAME, "h1")
        assert h1, "Hero h1 missing"
        assert "dream" in h1[0].text.lower() or "prompt" in h1[0].text.lower()

    def test_app_generator_form_present(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        assert self.driver.find_elements(By.ID, "zp-prompt"), "Prompt textarea missing"
        assert self.driver.find_elements(By.ID, "zp-appname"), "App name input missing"
        assert self.driver.find_elements(By.ID, "zp-color-select"), "Color select missing"

    def test_why_section_present(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        section = self.driver.find_element(By.ID, "why")
        scroll_to_element(self.driver, section)
        assert "why zappora" in section.text.lower()

    def test_how_section_present(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        section = self.driver.find_element(By.ID, "how")
        scroll_to_element(self.driver, section)
        assert "how zappora works" in section.text.lower()

    def test_features_section_present(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        section = self.driver.find_element(By.ID, "features")
        scroll_to_element(self.driver, section)
        assert "everything you need" in section.text.lower()

    def test_demo_video_embed(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        demo = self.driver.find_element(By.ID, "demo")
        scroll_to_element(self.driver, demo)
        iframes = demo.find_elements(By.TAG_NAME, "iframe")
        assert iframes, "Demo iframe missing"
        assert "youtube" in (iframes[0].get_attribute("src") or "").lower()

    def test_footer_copyright(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        footer = self.driver.find_element(By.TAG_NAME, "footer")
        scroll_to_element(self.driver, footer)
        assert "zappora" in footer.text.lower()
        assert "2026" in footer.text

    def test_login_modal_elements_exist(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        assert self.driver.find_elements(By.ID, "loginModal")
        assert self.driver.find_elements(By.ID, "loginForm")
        assert self.driver.find_elements(By.ID, "loginEmail")
        assert self.driver.find_elements(By.ID, "loginPassword")

    def test_signup_modal_elements_exist(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        assert self.driver.find_elements(By.ID, "signupModal")
        assert self.driver.find_elements(By.ID, "signupForm")
        assert self.driver.find_elements(By.ID, "signupEmail")
