"""Check ideal DC resistor-divider sharing across a capacitor stack."""

from fractions import Fraction
from math import isfinite

from .capacitor_balance_resistance import balance_resistance_matches
from .capacitor_series_models import SeriesCapacitorBalanceResistor, SeriesCapacitorSharing
from .casefold_mapping_lookup import casefolded_unique_index
from .component_rating_models import ComponentVoltageRatingRequirement
from .electrical_report_models import ElectricalCheck
from .native_pin_evidence import reliable_native_pin_assignments
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import native_open_pins, netlist_pin_net_assignments
from .rating_utilization import exact_measure


def balance_voltage_bound(
    group: SeriesCapacitorSharing, resistor: SeriesCapacitorBalanceResistor
) -> Fraction:
    own = exact_measure(resistor.maximum_ohms)
    others = sum(
        exact_measure(item.minimum_ohms)
        for item in group.dc_balancing
        if item.reference != resistor.reference
    )
    return exact_measure(group.maximum_stack_voltage_v) * own / (own + others)


def balancing_evidence_matches(group: SeriesCapacitorSharing, observed: NetlistContract) -> bool:
    """Require exact fitted resistor identities, inventories and net assignments."""
    pin_nets = netlist_pin_net_assignments(observed)
    reliable = reliable_native_pin_assignments(observed, exact_net_names=True)
    open_pins = native_open_pins(observed)
    dnp = {ref.casefold() for ref in observed.dnp_components}
    components = casefolded_unique_index(observed.components)
    symbols = casefolded_unique_index(observed.component_symbols)
    pin_numbers = casefolded_unique_index(observed.component_pin_numbers)
    for resistor in group.dc_balancing:
        ref = resistor.reference.casefold()
        part = components.get(ref)
        inventory = pin_numbers.get(ref, ())
        folded_inventory = {number.casefold() for number in inventory}
        if (
            part is None
            or ref.casefold() in dnp
            or part.footprint != resistor.expected_footprint
            or part.part_id != resistor.expected_part_id
            or symbols.get(ref) != resistor.expected_symbol
            or len(inventory) != len(folded_inventory)
            or folded_inventory != {pin.rsplit(".", 1)[1].casefold() for pin in resistor.pins}
            or not balance_resistance_matches(resistor, part.value)
        ):
            return False
        if any(
            pin.casefold() in open_pins
            or pin_nets.get(pin.casefold()) != (net,)
            or reliable.get(pin.casefold()) != net
            for pin, net in zip(resistor.pins, resistor.nets, strict=True)
        ):
            return False
    return True


def dc_balancing_checks(
    group: SeriesCapacitorSharing,
    requirements: dict[str, ComponentVoltageRatingRequirement],
    applicable: bool,
) -> tuple[ElectricalCheck, ...]:
    """Bound DC voltage using maximum own resistance and minimum other resistances."""
    checks: list[ElectricalCheck] = []
    for resistor in group.dc_balancing:
        check_id = f"capacitor-series/{group.id}/{resistor.requirement_id}/dc-voltage"
        if not applicable:
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail="Native balancing evidence differs.",
                )
            )
            checks.append(
                ElectricalCheck(
                    id=f"capacitor-series/{group.id}/{resistor.requirement_id}/dc-declared-stress",
                    status="NOT_APPLICABLE",
                    detail="Native balancing evidence differs.",
                )
            )
            continue
        stress = balance_voltage_bound(group, resistor)
        rating = requirements[resistor.requirement_id.casefold()]
        limit = exact_measure(
            rating.derated_allowable_voltage_v or rating.rated_working_voltage_v
        ) * exact_measure(rating.maximum_utilization_fraction)
        try:
            display = float(stress)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if stress <= limit else "FAIL",
                detail=(
                    f"Ideal DC sharing bounds {rating.reference} at {display:.6g} V. "
                    f"Resistance: {resistor.basis}. Negligible leakage: {resistor.negligible_leakage_basis}."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
        checks.append(
            ElectricalCheck(
                id=f"capacitor-series/{group.id}/{resistor.requirement_id}/dc-declared-stress",
                status="PASS"
                if stress <= exact_measure(rating.maximum_expected_voltage_v)
                else "FAIL",
                detail=(
                    f"Ideal DC sharing bound {display:.6g} V must fit {rating.reference}'s declared "
                    f"forward stress {rating.maximum_expected_voltage_v:g} V."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
    return tuple(checks)


def balancing_voltage_checks(
    group: SeriesCapacitorSharing, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    checks: list[ElectricalCheck] = []
    for resistor in group.dc_balancing:
        if resistor.allowable_voltage_v is None or resistor.maximum_voltage_utilization is None:
            continue
        check_id = f"capacitor-series/{group.id}/{resistor.requirement_id}/balance-voltage"
        if not applicable:
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail="Native balancing evidence differs.",
                )
            )
            continue
        stress = balance_voltage_bound(group, resistor)
        limit = exact_measure(resistor.allowable_voltage_v) * exact_measure(
            resistor.maximum_voltage_utilization
        )
        try:
            display = float(stress)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if stress <= limit else "FAIL",
                detail=(
                    f"DC balancing voltage for {resistor.reference} is {display:.6g} V versus reviewed "
                    f"{resistor.allowable_voltage_v:g} V allowance at utilization {resistor.maximum_voltage_utilization:g}. "
                    f"Basis: {resistor.voltage_rating_basis}."
                ),
                observed=display if isfinite(display) else None,
                unit="V",
            )
        )
    return tuple(checks)


def balancing_power_checks(
    group: SeriesCapacitorSharing, applicable: bool
) -> tuple[ElectricalCheck, ...]:
    """Bound resistor dissipation over independent resistance intervals."""
    checks: list[ElectricalCheck] = []
    for resistor in group.dc_balancing:
        if resistor.allowable_power_w is None or resistor.maximum_power_utilization is None:
            continue
        check_id = f"capacitor-series/{group.id}/{resistor.requirement_id}/balance-power"
        if not applicable:
            checks.append(
                ElectricalCheck(
                    id=check_id,
                    status="NOT_APPLICABLE",
                    detail="Native balancing evidence differs.",
                )
            )
            continue
        others = sum(
            exact_measure(item.minimum_ohms)
            for item in group.dc_balancing
            if item.reference != resistor.reference
        )
        own = min(
            max(others, exact_measure(resistor.minimum_ohms)), exact_measure(resistor.maximum_ohms)
        )
        power: Fraction = (
            exact_measure(group.maximum_stack_voltage_v) ** 2 * own / (own + others) ** 2
        )
        limit = exact_measure(resistor.allowable_power_w) * exact_measure(
            resistor.maximum_power_utilization
        )
        try:
            display = float(power)
        except OverflowError:
            display = float("inf")
        checks.append(
            ElectricalCheck(
                id=check_id,
                status="PASS" if power <= limit else "FAIL",
                detail=(
                    f"DC balancing dissipation for {resistor.reference} at {display:.6g} W versus reviewed "
                    f"{resistor.allowable_power_w:g} W allowance at utilization {resistor.maximum_power_utilization:g}. "
                    f"Basis: {resistor.power_rating_basis}."
                ),
                observed=display if isfinite(display) else None,
                unit="W",
            )
        )
    return tuple(checks)
