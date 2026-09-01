"""UI form interaction and accessibility baseline tests."""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait

from helpers import scroll_to_element, wait_for_body


@pytest.mark.usefixtures("driver")
class TestFormsAndUI:
    def test_prompt_textarea_accepts_input(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        textarea = self.driver.find_element(By.ID, "zp-prompt")
        textarea.clear()
        textarea.send_keys("A salon booking app with appointment scheduling")
        assert "salon" in textarea.get_attribute("value").lower()

    def test_app_name_input_accepts_input(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        inp = self.driver.find_element(By.ID, "zp-appname")
        inp.clear()
        inp.send_keys("SalonPro")
        assert inp.get_attribute("value") == "SalonPro"

    def test_color_picker_changes(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        select = Select(self.driver.find_element(By.ID, "zp-color-select"))
        select.select_by_value("#2563eb")
        color_input = self.driver.find_element(By.ID, "zp-color")
        assert color_input.get_attribute("value").lower() in ("#2563eb", "#2563EB")

    def test_images_have_alt_text(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        images = self.driver.find_elements(By.TAG_NAME, "img")
        assert images, "No images on homepage"
        missing_alt = [img.get_attribute("src") for img in images if not (img.get_attribute("alt") or "").strip()]
        assert len(missing_alt) <= len(images) * 0.3, f"Too many images missing alt text: {missing_alt[:3]}"

    def test_page_has_lang_attribute(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        lang = self.driver.find_element(By.TAG_NAME, "html").get_attribute("lang")
        assert lang, "HTML lang attribute missing"

    def test_focusable_elements_exist(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        focusable = self.driver.find_elements(By.CSS_SELECTOR, "a, button, input, textarea, select")
        assert len(focusable) >= 10, "Too few interactive elements on homepage"

    def test_carousel_images_load(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        carousel = self.driver.find_elements(By.CSS_SELECTOR, ".carousel-item img, .preview-section img")
        assert carousel, "Fitness preview carousel images missing"
        # At least one image should have natural dimensions or placeholder
        loaded = sum(1 for img in carousel if img.get_attribute("naturalWidth") or img.get_attribute("src"))
        assert loaded >= 1
