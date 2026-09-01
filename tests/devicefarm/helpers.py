"""Shared helpers for Zappora Device Farm production tests."""
import json
import os
import time
from urllib.parse import urljoin

import pytest
import requests
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.environ.get("ZAPPORA_BASE_URL", "https://zappora.co").rstrip("/")
API_BASE = os.environ.get("ZAPPORA_API_URL", "https://umb7hbo965.execute-api.us-east-1.amazonaws.com")
PREVIEW_API = os.environ.get(
    "ZAPPORA_PREVIEW_API_URL",
    "https://z3z8pdtgt5.execute-api.us-east-1.amazonaws.com/prod-rest-api",
)


def url(path: str) -> str:
    if path.startswith("http"):
        return path
    return urljoin(BASE_URL + "/", path.lstrip("/"))


def wait_for_body(driver, timeout=30):
    WebDriverWait(driver, timeout).until(EC.presence_of_element_located((By.TAG_NAME, "body")))


def wait_for_title_contains(driver, text: str, timeout=30):
    WebDriverWait(driver, timeout).until(lambda d: text.lower() in d.title.lower())


def scroll_to_element(driver, element):
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", element)
    time.sleep(0.3)


def get_meta_content(driver, name: str) -> str:
    elements = driver.find_elements(By.CSS_SELECTOR, f'meta[name="{name}"]')
    return elements[0].get_attribute("content") if elements else ""


def get_response(url_str: str, timeout=15, allow_redirects=True) -> requests.Response:
    return requests.get(url_str, timeout=timeout, allow_redirects=allow_redirects, headers={
        "User-Agent": "ZapporaDeviceFarm/1.0"
    })


def assert_status_ok(resp: requests.Response, label: str):
    assert resp.status_code < 400, f"{label} returned HTTP {resp.status_code}"


@pytest.fixture(scope="session")
def api_session():
    session = requests.Session()
    session.headers.update({"User-Agent": "ZapporaDeviceFarm/1.0", "Accept": "application/json"})
    return session
