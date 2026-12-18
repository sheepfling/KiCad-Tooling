"""Verify a mapped series resistor in the capacitor charge path."""

from fractions import Fraction

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments
from .power_paths import power_path_endpoint_issues
from .rating_utilization import exact_measure
from .resistor_paths import resistance_decimal_ohms


def rc_charge_path_check(
    requirement: ComponentVoltageRatingRequirement, observed: NetlistContract, base: str
) -> ElectricalCheck | None:
    charge = requirement.rc_charge
    resistor = charge.resistor if charge is not None else None
    if charge is None or resistor is None:
        return None
    part = lookup_unique_casefold(observed.components, resistor.reference)
    symbol = lookup_unique_casefold(observed.component_symbols, resistor.reference)
    inventory = lookup_unique_casefold(observed.component_pin_numbers, resistor.reference)
    dnp = {ref.casefold() for ref in observed.dnp_components}
    issues: list[str] = []
    if (
        part is None
        or symbol != "Device:R"
        or part.footprint != resistor.expected_footprint
        or part.part_id != resistor.expected_part_id
        or resistor.reference.casefold() in dnp
        or resistor.reference.casefold() == requirement.reference.casefold()
        or inventory is None
        or len(inventory) != 2
        or {n.casefold() for n in inventory}
        != {p.rpartition(".")[2].casefold() for p in resistor.pins}
    ):
        issues.append("native resistor identity, population or inventory differs")
    if resistor.minimum_nominal_ohm is not None and resistor.maximum_nominal_ohm is not None:
        nominal = None if part is None else resistance_decimal_ohms(part.value)
        if nominal is None or not (
            exact_measure(resistor.minimum_nominal_ohm)
            <= nominal
            <= exact_measure(resistor.maximum_nominal_ohm)
        ):
            issues.append("native nominal resistance is missing or outside reviewed bounds")
    if resistor.tolerance_fraction is not None:
        nominal = None if part is None else resistance_decimal_ohms(part.value)
        if nominal is None or nominal <= 0:
            issues.append("native nominal resistance is unavailable")
        else:
            tolerance = exact_measure(resistor.tolerance_fraction)
            low = Fraction(nominal) * (1 - tolerance)
            high = Fraction(nominal) * (1 + tolerance)
            if low < exact_measure(charge.minimum_series_resistance_ohm) or high > exact_measure(
                charge.maximum_series_resistance_ohm
            ):
                issues.append("toleranced resistance exceeds the reviewed charge bounds")
    assignments = netlist_pin_net_assignments(observed)
    open_pins = native_open_pins(observed)
    if any(
        pin.casefold() in open_pins or assignments.get(pin.casefold()) != (net,)
        for pin, net in zip(resistor.pins, resistor.nets, strict=True)
    ):
        issues.append("resistor pin assignments differ")
    if len(set(requirement.nets) & set(resistor.nets)) != 1:
        issues.append("resistor must meet exactly one capacitor net")
    if charge.source_endpoint is not None:
        endpoint = charge.source_endpoint
        if endpoint.reference.casefold() == requirement.reference.casefold():
            issues.append("charge source endpoint cannot be the capacitor")
        if endpoint.net in requirement.nets:
            issues.append("charge source endpoint must be on the source side")
        issues.extend(power_path_endpoint_issues(endpoint, observed))
    return ElectricalCheck(
        id=f"{base}/rc-charge-path",
        status="FAIL" if issues else "PASS",
        detail=(
            f"{resistor.reference}: {'; '.join(issues)}."
            if issues
            else f"{resistor.reference} matches the mapped series charge path."
        ),
    )
