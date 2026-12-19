"""Validate component identities across authored test-access decisions."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .pcb_test_access_models import TestAccessDecision


def validate_test_access_identities(decisions: tuple[TestAccessDecision, ...]) -> None:
    """Require one symbol and footprint per component across all access roles."""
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
