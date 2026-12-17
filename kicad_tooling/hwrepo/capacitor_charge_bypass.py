"""Review bounded resistor bridges around a mapped charge resistor."""

from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .resistor_chain_paths import resistor_chain_paths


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
    if not evidence_matches:
        return ElectricalCheck(
            id=f"{base}/rc-charge-bypass",
            status="NOT_APPLICABLE",
            detail="Charge bypass was not screened because mapped native evidence differs.",
        )
    paths = resistor_chain_paths(
        observed,
        resistor.nets,
        screen.maximum_parts,
        screen.maximum_resistance_ohm,
        excluded_references=frozenset({resistor.reference, requirement.reference}),
    )
    known = tuple(path for path in paths if path.resistance is not None)
    unknown = tuple(path for path in paths if path.resistance is None)
    descriptions = [
        f"{' → '.join(path.references)} ({float(path.resistance):g} ohm)"
        for path in known
        if path.resistance is not None
    ]
    descriptions.extend(f"{' → '.join(path.references)} (unknown resistance)" for path in unknown)
    status = "FAIL" if known else "NOT_RUN" if unknown else "PASS"
    return ElectricalCheck(
        id=f"{base}/rc-charge-bypass",
        status=status,
        detail=(
            f"Possible charge-resistor bypass: {'; '.join(descriptions)}. Basis: {screen.basis}."
            if descriptions
            else f"No bounded fitted resistor bypass found. Basis: {screen.basis}."
        ),
    )
