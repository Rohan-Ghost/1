"""Static checks for the home page header handling and generate flow."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
INDEX = (FRONTEND / "index.html").read_text(encoding="utf-8")
PREVIEW_S = (FRONTEND / "preview" / "s.html").read_text(encoding="utf-8")


def _function_body(html: str, signature: str) -> str:
    match = re.search(rf"{signature}\(.*?\n}}\n", html, re.S)
    assert match, f"{signature} not found"
    return match.group(0)


def _has_id(html: str, element_id: str) -> bool:
    return re.search(rf'id=["\']{element_id}["\']', html) is not None


class TestHomeHeaderHandling(unittest.TestCase):
    """The shared header component owns the account UI; legacy setters must not throw."""

    def test_setters_return_early_when_legacy_elements_are_missing(self):
        for name in ("function setLoggedInUI", "function setLoggedOutUI"):
            with self.subTest(setter=name):
                body = _function_body(INDEX, name)
                self.assertRegex(body, r"if \(!loggedOut \|\| !loggedIn\) return;")

    def test_setters_do_not_dereference_getelementbyid_directly(self):
        for name in ("function setLoggedInUI", "function setLoggedOutUI"):
            with self.subTest(setter=name):
                body = _function_body(INDEX, name)
                self.assertNotRegex(body, r"getElementById\([^)]*\)\.(classList|textContent)")


class TestPreservedBehavior(unittest.TestCase):
    def test_generate_still_prompts_login_when_unauthenticated(self):
        body = _function_body(INDEX, "async function zapporaGenerate")
        self.assertIn("openModal('loginModal')", body)

    def test_home_still_uses_shared_header_component(self):
        self.assertIn('<header id="website-header"></header>', INDEX)
        self.assertIn("components/website-header-loader.js", INDEX)

    def test_preview_page_keeps_its_own_header_elements(self):
        for element_id in ("loggedOutState", "loggedInState"):
            with self.subTest(element_id=element_id):
                self.assertTrue(_has_id(PREVIEW_S, element_id))


if __name__ == "__main__":
    unittest.main()
