"""SF2 stage: ApplyScaleProfile → ProvisionInfra."""

from __future__ import annotations

from typing import Any, Dict

from provisioning.zone_provisioner import provision_infrastructure


def run_infra(state: Dict[str, Any]) -> Dict[str, Any]:
    ir = state["ir"]
    compliance = state["compliance"]
    plan_architecture = state["plan_architecture"]
    backend = state["backend"]
    scale_profile = plan_architecture.get("scaleProfile") or state["plan"].get("scaleProfile", "SP-100K")

    infra = provision_infrastructure(
        ir,
        compliance["zone"],
        scale_profile,
        plan_architecture=plan_architecture,
    )
    ir["infra"] = infra
    tenant_config = state.get("tenant_config") or backend.get("tenant") or {}

    return {
        "infra": infra,
        "scale_profile": scale_profile,
        "ir": ir,
        "tenant_config": tenant_config,
    }
