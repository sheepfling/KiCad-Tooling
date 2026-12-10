"""Validation for native thermal-via pad-copper evidence in PCB snapshots."""

from __future__ import annotations

from collections.abc import Mapping
from collections.abc import Set as AbstractSet

from .pcb_connectivity_observations import PcbPadConnectivityObservation
from .pcb_snapshot_schema import (
    PCB_SNAPSHOT_SCHEMA_THERMAL_VIA_PAD_COPPER,
    PCB_SNAPSHOT_SCHEMA_VIA_COPPER_CONTAINMENT,
    PCB_SNAPSHOT_SCHEMA_VIA_COPPER_EDGE_CLEARANCE,
)
from .pcb_thermal_via_models import PcbThermalViaPadCopperObservation


def validate_thermal_via_pad_copper_snapshot(
    *,
    schema_version: int,
    observations: tuple[PcbThermalViaPadCopperObservation, ...],
    requests_sha256: str | None,
    model_fields_set: AbstractSet[str],
    pads_by_reference: Mapping[str, PcbPadConnectivityObservation],
    via_ids: AbstractSet[str],
) -> None:
    """Enforce the source-bound thermal-via geometry request contract."""
    if schema_version >= PCB_SNAPSHOT_SCHEMA_THERMAL_VIA_PAD_COPPER:
        if (
            "thermal_via_pad_copper_observations" not in model_fields_set
            or "thermal_via_pad_copper_requests_sha256" not in model_fields_set
        ):
            raise ValueError(
                "Native PCB schema v16 requires explicit thermal-via pad-copper evidence"
            )
        if (requests_sha256 is None) != (not observations):
            raise ValueError(
                "Native thermal-via pad-copper request hash and observations must be paired"
            )
    elif requests_sha256 is not None or observations:
        raise ValueError(
            "Thermal-via pad-copper evidence requires native PCB schema "
            f"v{PCB_SNAPSHOT_SCHEMA_THERMAL_VIA_PAD_COPPER}+"
        )
    if schema_version < PCB_SNAPSHOT_SCHEMA_THERMAL_VIA_PAD_COPPER:
        return
    requirement_ids = [item.requirement_id.casefold() for item in observations]
    if len(set(requirement_ids)) != len(requirement_ids):
        raise ValueError("Native PCB evidence contains duplicate thermal-via requirements")
    for observation in observations:
        pad = pads_by_reference.get(observation.pad.casefold())
        if observation.status == "MEASURED":
            if pad is None or pad.net != observation.observed_pad_net:
                raise ValueError(
                    "Measured thermal-via pad-copper observation disagrees with native pad data"
                )
        elif observation.status == "PAD_MISSING" and pad is not None:
            raise ValueError("Missing thermal-via pad observation exists in native pad data")
        if any(item.via_id not in via_ids for item in observation.via_observations):
            raise ValueError("Thermal-via pad-copper observation refers to an unknown native via")
        if schema_version >= PCB_SNAPSHOT_SCHEMA_VIA_COPPER_CONTAINMENT and any(
            "copper_fully_contained_in_pad_copper" not in item.model_fields_set
            for item in observation.via_observations
        ):
            raise ValueError(
                "Native PCB schema v17 requires explicit via-copper containment results"
            )
        if schema_version >= PCB_SNAPSHOT_SCHEMA_VIA_COPPER_EDGE_CLEARANCE and any(
            "via_copper_edge_clearance_nm" not in item.model_fields_set
            or (
                item.copper_fully_contained_in_pad_copper is True
                and item.via_copper_edge_clearance_nm is None
            )
            for item in observation.via_observations
        ):
            raise ValueError(
                "Native PCB schema v18 requires via-copper edge-clearance measurements"
            )
