"""Verify a mapped resistor directly spans the capacitor's native nets."""

from fractions import Fraction

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .native_pin_evidence import exact_native_pin_assignments
from .native_pin_identity import native_pin_key
from .netlist_contract_models import NetlistContract
from .power_paths import power_path_endpoint_issues
from .rating_utilization import exact_measure
from .resistor_paths import resistance_decimal_ohms


def discharge_path_check(
    requirement: ComponentVoltageRatingRequirement, observed: NetlistContract, base: str
) -> ElectricalCheck | None:
    envelope = requirement.discharge_time
    resistor = envelope.resistor if envelope is not None else None
    if resistor is None or envelope is None:
        return None
    issues: list[str] = []
    part = lookup_unique_casefold(observed.components, resistor.reference)
    symbol = lookup_unique_casefold(observed.component_symbols, resistor.reference)
    inventory = lookup_unique_casefold(observed.component_pin_numbers, resistor.reference)
    dnp = {ref.casefold() for ref in observed.dnp_components}
    if resistor.reference.casefold() == requirement.reference.casefold():
        issues.append("resistor and capacitor references must differ")
    if (
        part is None
        or symbol != resistor.expected_symbol
        or part.footprint != resistor.expected_footprint
        or part.part_id != resistor.expected_part_id
        or resistor.reference.casefold() in dnp
        or inventory is None
        or len(inventory) != 2
        or set(inventory) != {native_pin_key(pin)[1] for pin in resistor.pins}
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
    if resistor.tolerance_fraction is not None and part is not None:
        nominal = resistance_decimal_ohms(part.value)
        if nominal is None:
            issues.append("native resistance is unavailable for tolerance review")
        else:
            tolerance = exact_measure(resistor.tolerance_fraction)
            low = Fraction(nominal) * (1 - tolerance)
            high = Fraction(nominal) * (1 + tolerance)
            if high > exact_measure(envelope.maximum_discharge_resistance_ohm):
                issues.append("toleranced resistance exceeds the discharge-time bound")
            if envelope.stress is not None and low < exact_measure(
                envelope.stress.minimum_resistance_ohm
            ):
                issues.append("toleranced resistance falls below the discharge-stress bound")
            if envelope.injected_stress is not None and low < exact_measure(
                envelope.injected_stress.minimum_resistance_ohm
            ):
                issues.append("toleranced resistance falls below the injected-stress bound")
    assignments = exact_native_pin_assignments(observed)
    actual = [assignments.get(native_pin_key(pin)) for pin in resistor.pins]
    if None in actual or set(actual) != set(requirement.nets) or len(set(requirement.nets)) != 2:
        issues.append("resistor does not uniquely span the capacitor's declared nets")
    endpoint = envelope.injection.source_endpoint if envelope.injection is not None else None
    if endpoint is not None:
        if endpoint.net not in requirement.nets:
            issues.append("injection source must meet a capacitor net")
        if endpoint.reference.casefold() in {
            requirement.reference.casefold(),
            resistor.reference.casefold(),
        }:
            issues.append("injection source must differ from the capacitor and resistor")
        issues.extend(power_path_endpoint_issues(endpoint, observed))
    return ElectricalCheck(
        id=f"{base}/discharge-path",
        status="FAIL" if issues else "PASS",
        detail=(
            f"{resistor.reference}: {'; '.join(issues)}."
            if issues
            else f"{resistor.reference} matches the mapped direct discharge path."
        ),
    )
