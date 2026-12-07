"""Review I2C controller signal pins assigned directly to named rails."""

from __future__ import annotations

from .bus_signal_roles import i2c_signal_role
from .design_lint_named_rail_candidate_evidence import (
    I2cSignalNamedRailEvidence,
    NamedRailSignalCandidate,
)
from .design_lint_rule_types import DesignLintRuleId
from .named_rail_pin_evidence import (
    NamedRailPinSource,
    assigned_named_rail_connector_pins,
    assigned_named_rail_ic_pins,
)
from .netlist_contract_models import NetlistContract
from .schematic_power_symbol_models import SchematicPowerSymbolNames

RULE_ID: DesignLintRuleId = "bus.i2c_signal_on_named_rail"


def i2c_signal_on_named_rail_candidates(
    observed: NetlistContract,
    schematic_power_symbols: SchematicPowerSymbolNames | None = None,
    *,
    netlist_sha256: str | None = None,
) -> tuple[NamedRailSignalCandidate, ...]:
    """Review fitted IC or connector SDA/SCL pins assigned directly to named rails.

    Bounded native pin functions, connector identity, and net labels are review
    clues. This check does not infer that the rail connection is wrong or that
    the I2C endpoint is required.
    """
    if schematic_power_symbols is not None and (
        netlist_sha256 is None or schematic_power_symbols.netlist_sha256 != netlist_sha256
    ):
        raise ValueError("Power-symbol context must match the current native netlist")
    candidates: list[NamedRailSignalCandidate] = []
    pin_evidence = (
        *assigned_named_rail_ic_pins(observed, schematic_power_symbols=schematic_power_symbols),
        *assigned_named_rail_connector_pins(
            observed, schematic_power_symbols=schematic_power_symbols
        ),
    )
    for item in pin_evidence:
        pin_role = i2c_signal_role(item.function)
        if pin_role is None:
            continue

        candidates.append(
            NamedRailSignalCandidate.from_source_evidence(
                I2cSignalNamedRailEvidence(
                    pin=NamedRailPinSource(
                        observed=observed,
                        evidence=item,
                        schematic_power_symbols=schematic_power_symbols,
                    ),
                    role=pin_role,
                ),
                subject=f"{item.pin}: {item.function} on {item.rail_role} net {item.net_name}",
                message=(
                    f"The native I2C pin function is {pin_role}, while its single assigned "
                    f"net label ({item.net_name!r}) is recognized as {item.rail_role}. Review whether "
                    "this is an intentional rail strap or a pin-assignment issue. The function "
                    "and label are review clues, not proof of electrical potential, required "
                    "bus membership, or a defect; this check does not assess PCB copper or "
                    "physical continuity."
                ),
            )
        )

    return tuple(sorted(candidates, key=lambda item: (item.subject.casefold(), item.subject)))
