"""Review SWD signal pins assigned directly to named rails."""

from __future__ import annotations

from .design_lint_named_rail_candidate_evidence import (
    NamedRailSignalCandidate,
    SwdSignalNamedRailEvidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .model_primitives import Digest
from .named_rail_pin_evidence import (
    NamedRailPinSource,
    assigned_named_rail_connector_pins,
    assigned_named_rail_ic_pins,
)
from .netlist_contract_models import NetlistContract
from .schematic_power_symbol_models import SchematicPowerSymbolNames
from .swd_endpoint_inventory import SwdEndpointInventory

RULE_ID: DesignLintRuleId = "bus.swd_signal_on_named_rail"


def swd_signal_on_named_rail_candidates(
    observed: NetlistContract,
    schematic_power_symbols: SchematicPowerSymbolNames | None = None,
    *,
    netlist_sha256: Digest | None = None,
) -> tuple[NamedRailSignalCandidate, ...]:
    """Review complete SWD endpoints whose SWDIO/SWCLK pin uses a named rail."""
    if schematic_power_symbols is not None and (
        netlist_sha256 is None or schematic_power_symbols.netlist_sha256 != netlist_sha256
    ):
        raise ValueError("Power-symbol context must match the current native netlist")
    inventory = SwdEndpointInventory.from_netlist(observed)
    pins = (
        *assigned_named_rail_ic_pins(observed, schematic_power_symbols=schematic_power_symbols),
        *assigned_named_rail_connector_pins(
            observed, schematic_power_symbols=schematic_power_symbols
        ),
    )
    roles_by_pin = {
        item.pin.casefold(): item
        for reference in sorted({pin.reference for pin in pins}, key=str.casefold)
        for item in inventory.named_rail_signal_pins(reference)
    }
    candidates: list[NamedRailSignalCandidate] = []
    for pin in pins:
        identity = roles_by_pin.get(pin.pin.casefold())
        if identity is None:
            continue
        source = SwdSignalNamedRailEvidence(
            pin=NamedRailPinSource(
                observed=observed,
                evidence=pin,
                schematic_power_symbols=schematic_power_symbols,
            ),
            role=identity.role,
            identity_basis=identity.identity_basis,
        )
        candidates.append(
            NamedRailSignalCandidate.from_source_evidence(
                source,
                subject=f"{pin.pin}: {pin.function} on {pin.rail_role} net {pin.net_name}",
                message=(
                    f"Native SWD {identity.role.upper()} function {pin.function!r} is assigned "
                    f"to a net whose label is recognized as {pin.rail_role} ({pin.net_name!r}); "
                    f"endpoint identity comes from its {identity.identity_basis}. Review whether "
                    "this is intentional or a pin-assignment issue. Function text and net labels "
                    "do not prove that SWD is enabled, that the label reflects electrical "
                    "potential, or that this is a defect. Pull-up/down paths, PCB copper, and "
                    "physical continuity are not assessed."
                ),
            )
        )
    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
