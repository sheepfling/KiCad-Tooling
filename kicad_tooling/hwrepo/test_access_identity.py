"""Validate component identities across authored test-access decisions."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pcb_test_access_models import TestAccessDecision
    from .power_connectivity_models import PowerConnectivityAnalysis


def validate_test_access_identities(decisions: tuple[TestAccessDecision, ...]) -> None:
    """Require one symbol and footprint per component across all access roles."""
    access_component_identities(decisions)


def access_component_identities(
    decisions: tuple[TestAccessDecision, ...],
) -> dict[str, tuple[str, str]]:
    """Collect validated component identities for cross-contract comparison."""
    identities: dict[str, tuple[str, str]] = {}
    for decision in decisions:
        if decision.mode != "required":
            continue
        for endpoint in decision.endpoints:
            entries = [(endpoint.reference, endpoint.symbol, endpoint.footprint)]
            target = endpoint.copper_target
            if target is not None:
                entries.append((target.pin.rsplit(".", 1)[0], target.symbol, target.footprint))
            for reference, symbol, footprint in entries:
                identity = (symbol, footprint)
                if identities.setdefault(reference.casefold(), identity) != identity:
                    raise ValueError(
                        f"Test-access requirements conflict on {reference} symbol or footprint"
                    )
    return identities


def validate_access_external_identities(
    decisions: tuple[TestAccessDecision, ...],
    identities: Mapping[str, tuple[str | None, str | None]],
    *,
    owner: str,
) -> None:
    """Reject a shared component whose independently authored identity disagrees."""
    for reference, (symbol, footprint) in access_component_identities(decisions).items():
        expected = identities.get(reference)
        if expected is not None and (
            (expected[0] is not None and expected[0] != symbol)
            or (expected[1] is not None and expected[1] != footprint)
        ):
            raise ValueError(f"Test access and {owner} conflict on {reference} symbol or footprint")


def validate_access_power_identities(
    decisions: tuple[TestAccessDecision, ...], power: PowerConnectivityAnalysis
) -> None:
    """Reconcile test access with independently authored direct-power endpoints."""
    identities = {
        endpoint.reference.casefold(): (endpoint.symbol, endpoint.footprint)
        for rail in power.rails
        for endpoint in (
            *(item for group in rail.source_groups for item in group.endpoints),
            *(item for load in rail.loads for item in load.endpoints),
        )
    }
    validate_access_external_identities(decisions, identities, owner="direct power")
