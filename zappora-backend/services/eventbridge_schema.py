"""EventBridge contract for sf2-trigger bus."""

from __future__ import annotations

from typing import Final

BUS_NAME_DEFAULT: Final[str] = "sf2-trigger"
RULE_NAME_DEFAULT: Final[str] = "sf2-trigger-rule"
LAMBDA_NAME_DEFAULT: Final[str] = "sf2-trigger"

EVENT_SOURCE: Final[str] = "zappora.payments"
EVENT_DETAIL_TYPE: Final[str] = "SF2DeploymentRequested"
