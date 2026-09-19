"""Amazon Location Service geocoding for tenant maps module."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

PLACE_INDEX_NAME = os.environ.get("AMAZON_LOCATION_PLACE_INDEX", "") or os.environ.get("LOCATION_PLACE_INDEX_NAME", "")
LOCATION_REGION = os.environ.get("LOCATION_REGION", os.environ.get("AWS_REGION", "us-east-1"))
DEFAULT_BIAS = os.environ.get("LOCATION_BIAS_COUNTRY", "IND")


def is_configured() -> bool:
    return bool(PLACE_INDEX_NAME)


def geocode_address(address: str) -> Dict[str, Any]:
    if not address.strip():
        raise ValueError("address is required.")
    if not is_configured():
        raise RuntimeError("Amazon Location Service is not configured (AMAZON_LOCATION_PLACE_INDEX).")

    client = boto3.client("location", region_name=LOCATION_REGION)
    params: Dict[str, Any] = {
        "IndexName": PLACE_INDEX_NAME,
        "Text": address,
        "MaxResults": 1,
    }
    if len(DEFAULT_BIAS) == 3:
        params["FilterCountries"] = [DEFAULT_BIAS]
    try:
        response = client.search_place_index_for_text(**params)
    except ClientError as exc:
        logger.error("Location search failed: %s", exc)
        raise RuntimeError(f"Geocoding failed: {exc.response['Error'].get('Message', exc)}") from exc

    results: List[Dict[str, Any]] = response.get("Results") or []
    if not results:
        return {
            "address": address,
            "lat": None,
            "lng": None,
            "label": address[:120],
            "provider": "amazon_location",
            "resolved": False,
        }

    place = results[0].get("Place") or {}
    geometry = place.get("Geometry") or {}
    point = geometry.get("Point") or [None, None]
    lng, lat = (point[0], point[1]) if len(point) >= 2 else (None, None)
    return {
        "address": place.get("Label") or address,
        "lat": lat,
        "lng": lng,
        "label": place.get("Label") or address[:120],
        "provider": "amazon_location",
        "resolved": lat is not None and lng is not None,
    }
