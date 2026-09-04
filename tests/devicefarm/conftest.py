"""Pytest configuration for Zappora Device Farm production tests."""
import os

import boto3
import pytest
from selenium import webdriver

from helpers import BASE_URL, url

ZAPPORA_HOME_URL = os.environ.get("ZAPPORA_HOME_URL", f"{BASE_URL}/home")


def _create_testgrid_driver(browser: str, platform: str):
    project_arn = os.environ.get("TESTGRID_PROJECT_ARN")
    if not project_arn:
        raise ValueError("TESTGRID_PROJECT_ARN is required for desktop browser tests")

    client = boto3.client("devicefarm", region_name=os.environ.get("AWS_REGION", "us-west-2"))
    grid_url = client.create_test_grid_url(projectArn=project_arn, expiresInSeconds=900)["url"]

    browser_key = browser.lower().replace(" ", "")
    if browser_key in ("microsoftedge", "edge"):
        options = webdriver.EdgeOptions()
        options.set_capability("browserName", "MicrosoftEdge")
        options.set_capability("ms:edgeChromium", True)
    elif browser_key == "firefox":
        options = webdriver.FirefoxOptions()
        options.set_capability("browserName", "firefox")
    else:
        options = webdriver.ChromeOptions()
        options.set_capability("browserName", browser)

    options.set_capability("platformName", platform)
    options.set_capability("browserVersion", "latest")
    return webdriver.Remote(command_executor=grid_url, options=options)


@pytest.fixture(scope="session")
def zappora_base_url():
    return BASE_URL


@pytest.fixture(scope="session")
def zappora_home_url():
    return ZAPPORA_HOME_URL


@pytest.fixture(scope="class")
def driver(request):
    browser = os.environ.get("TESTGRID_BROWSER", "chrome")
    platform = os.environ.get("TESTGRID_PLATFORM", "windows")
    drv = _create_testgrid_driver(browser=browser, platform=platform)
    drv.set_page_load_timeout(90)
    drv.set_script_timeout(30)
    request.cls.driver = drv
    request.cls.base_url = BASE_URL
    yield drv
    drv.quit()
