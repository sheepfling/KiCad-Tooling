"""Verify a mapped series resistor in the capacitor charge path."""

from .casefold_mapping_lookup import lookup_unique_casefold
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_assignments


def rc_charge_path_check(
    requirement: ComponentVoltageRatingRequirement, observed: NetlistContract, base: str
) -> ElectricalCheck | None:
    charge = requirement.rc_charge
    resistor = charge.resistor if charge is not None else None
    if resistor is None:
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
    assignments = netlist_pin_net_assignments(observed)
    if any(
        assignments.get(pin.casefold()) != (net,)
        for pin, net in zip(resistor.pins, resistor.nets, strict=True)
    ):
        issues.append("resistor pin assignments differ")
    if len(set(requirement.nets) & set(resistor.nets)) != 1:
        issues.append("resistor must meet exactly one capacitor net")
    return ElectricalCheck(
        id=f"{base}/rc-charge-path",
        status="FAIL" if issues else "PASS",
        detail=(
            f"{resistor.reference}: {'; '.join(issues)}."
            if issues
            else f"{resistor.reference} matches the mapped series charge path."
        ),
    )
