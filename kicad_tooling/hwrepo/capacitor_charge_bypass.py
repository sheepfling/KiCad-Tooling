"""Review bounded resistor bridges around a mapped charge resistor."""

from .capacitor_resistive_bypass import capacitor_resistive_bypass_check
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract


def charge_bypass_check(
    requirement: ComponentVoltageRatingRequirement,
    observed: NetlistContract,
    base: str,
    evidence_matches: bool,
) -> ElectricalCheck | None:
    """Screen only the authored span and bounded fitted resistor chains."""
    charge = requirement.rc_charge
    resistor = charge.resistor if charge is not None else None
    screen = charge.bypass if charge is not None else None
    if resistor is None or screen is None:
        return None
    return capacitor_resistive_bypass_check(
        observed,
        base,
        "rc-charge-bypass",
        resistor.nets,
        screen,
        frozenset({resistor.reference, requirement.reference}),
        evidence_matches,
    )
