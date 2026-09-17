"""Tests for SF2 v2 pipeline artifact bucket guard."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

BACKEND = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND))

from botocore.exceptions import ClientError

from sf2.pipeline_state import ensure_artifact_bucket


class TestSf2PipelineState(unittest.TestCase):
    def test_missing_bucket_raises_actionable_error(self):
        error = ClientError({"Error": {"Code": "NoSuchBucket", "Message": "missing"}}, "HeadBucket")
        with patch("sf2.pipeline_state._s3") as mock_s3:
            mock_s3.return_value.head_bucket.side_effect = error
            with self.assertRaises(RuntimeError) as ctx:
                ensure_artifact_bucket()
            self.assertIn("zappora-tenant-artifacts-prod", str(ctx.exception))
            self.assertIn("create-sf2-artifact-bucket", str(ctx.exception))

    def test_existing_bucket_passes(self):
        with patch("sf2.pipeline_state._s3") as mock_s3:
            mock_s3.return_value.head_bucket.return_value = {}
            ensure_artifact_bucket()


if __name__ == "__main__":
    unittest.main()
