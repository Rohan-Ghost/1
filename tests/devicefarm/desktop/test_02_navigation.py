"""Navigation and header/footer link tests."""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from helpers import scroll_to_element, wait_for_body, wait_for_title_contains


@pytest.mark.usefixtures("driver")
class TestNavigation:
    def test_header_brand_link(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        brand = WebDriverWait(self.driver, 20).until(
            lambda d: d.find_elements(By.CSS_SELECTOR, ".zappora-header__brand, a[aria-label='Zappora home']")
        )
        assert brand, "Header brand link missing"

    def test_header_pricing_link(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        links = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='deploy'], a[data-nav='pricing']")
        assert links, "Pricing nav link missing"
        links[0].click()
        WebDriverWait(self.driver, 30).until(lambda d: "deploy" in d.current_url.lower())
        assert "deploy" in self.driver.current_url.lower()

    def test_anchor_navigation_to_why(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        link = self.driver.find_element(By.CSS_SELECTOR, "a[href='#why'], a[href='/home#why']")
        scroll_to_element(self.driver, link)
        link.click()
        WebDriverWait(self.driver, 15).until(
            lambda d: d.execute_script("return document.getElementById('why') !== null")
        )
        why = self.driver.find_element(By.ID, "why")
        assert why.is_displayed()

    def test_footer_product_links(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        footer = self.driver.find_element(By.TAG_NAME, "footer")
        scroll_to_element(self.driver, footer)
        assert footer.find_elements(By.CSS_SELECTOR, "a[href='#why']")
        assert footer.find_elements(By.CSS_SELECTOR, "a[href='#how']")
        assert footer.find_elements(By.CSS_SELECTOR, "a[href='#features']")

    def test_social_links_have_hrefs(self, zappora_home_url):
        self.driver.get(zappora_home_url)
        wait_for_body(self.driver)
        footer = self.driver.find_element(By.TAG_NAME, "footer")
        scroll_to_element(self.driver, footer)
        social = footer.find_elements(By.CSS_SELECTOR, "a[href*='instagram'], a[href*='linkedin'], a[href*='youtube']")
        assert len(social) >= 2, "Expected social media links in footer"

    def test_pricing_page_back_to_home(self, zappora_base_url):
        self.driver.get(f"{zappora_base_url}/deploy/deploy.html")
        wait_for_body(self.driver)
        wait_for_title_contains(self.driver, "pricing")
        home_links = self.driver.find_elements(By.CSS_SELECTOR, "a[href*='home'], a[href='/'], .zappora-header__brand")
        assert home_links, "No home link on pricing page"
