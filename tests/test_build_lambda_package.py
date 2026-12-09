"""validate_package must reject Lambda builds that cannot import (Step 9 outage). No network/AWS."""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("build_lambda_package", ROOT / "scripts" / "build_lambda_package.py")
blp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(blp)


def _good_tree(base: Path) -> Path:
    for rel in ("index.py", "router.py", "sf2_queue_consumer.py"):
        (base / rel).write_text("x = 1\n")
    (base / "razorpay").mkdir()
    (base / "razorpay" / "client.py").write_text(
        "import os\n    # pkg_resources not available in Lambda runtime\n"
    )
    return base


class TestValidatePackage(unittest.TestCase):
    def test_good_tree_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            blp.validate_package(_good_tree(Path(tmp)))

    def test_rejects_pkg_resources_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = _good_tree(Path(tmp))
            (base / "razorpay" / "client.py").write_text("import pkg_resources\n")
            with self.assertRaisesRegex(RuntimeError, "pkg_resources"):
                blp.validate_package(base)

    def test_rejects_windows_binaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = _good_tree(Path(tmp))
            (base / "_rust.pyd").write_bytes(b"")
            with self.assertRaisesRegex(RuntimeError, "Windows"):
                blp.validate_package(base)

    def test_rejects_missing_consumer_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = _good_tree(Path(tmp))
            (base / "sf2_queue_consumer.py").unlink()
            with self.assertRaisesRegex(RuntimeError, "sf2_queue_consumer.py"):
                blp.validate_package(base)

    def test_committed_razorpay_patch_has_no_pkg_resources_import(self):
        text = blp.RAZORPAY_PATCH.read_text(encoding="utf-8")
        self.assertIsNone(blp._PKG_RESOURCES_IMPORT.search(text))


if __name__ == "__main__":
    unittest.main()
