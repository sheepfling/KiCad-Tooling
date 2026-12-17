"""Review bounded bridges across a mapped discharge resistor."""

from .capacitor_resistive_bypass import capacitor_resistive_bypass_check
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract


def discharge_bypass_check(
    requirement: ComponentVoltageRatingRequirement,
    observed: NetlistContract,
    base: str,
    evidence_matches: bool,
) -> ElectricalCheck | None:
    envelope = requirement.discharge_time
    resistor = envelope.resistor if envelope is not None else None
    screen = envelope.bypass if envelope is not None else None
    if resistor is None or screen is None:
        return None
    return capacitor_resistive_bypass_check(
        observed,
        base,
        "discharge-bypass",
        requirement.nets,
        screen,
        frozenset({resistor.reference, requirement.reference}),
        evidence_matches,
    )
