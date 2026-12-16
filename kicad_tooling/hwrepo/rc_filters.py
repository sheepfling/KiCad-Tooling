"""Deterministic checks for explicitly mapped first-order RC low-pass filters."""

from __future__ import annotations

import math
from collections.abc import Set as AbstractSet
from decimal import Decimal, DecimalException, localcontext
from fractions import Fraction

from .capacitance_values import parse_capacitance_pf
from .capacitor_symbols import is_capacitor_symbol
from .casefold_mapping_lookup import lookup_unique_casefold as _lookup
from .component_references import is_capacitor_reference
from .netlist_contract_models import ComponentContract, NetlistContract
from .rc_filter_models import (
    RcFilterCoverageEntry,
    RcFilterCoverageReport,
    RcFilterMap,
    RcFilterRequirement,
)
from .rc_resistor_power import evaluate_rc_power_for_filter
from .resistor_inventory import unparsed_resistors_on_net
from .resistor_paths import (
    direct_resistors,
    resistance_decimal_ohms,
)

_TAU = Decimal("6.2831853071795864769252867665590057683943387987502")


def _pin_nets(observed: NetlistContract, pin: str) -> tuple[str, ...]:
    return tuple(
        sorted(
            net
            for net, pins in observed.nets.items()
            if any(candidate.casefold() == pin.casefold() for candidate in pins)
        )
    )


def _component_issues(
    observed: NetlistContract,
    reference: str,
    expected_symbol: str,
    expected_footprint: str,
    expected_pins: tuple[str, str],
    dnp: AbstractSet[str],
    expected_part_id: str | None = None,
) -> list[str]:
    issues: list[str] = []
    component: ComponentContract | None = _lookup(observed.components, reference)
    if component is None:
        issues.append(f"Mapped component {reference} is missing or ambiguous in the native netlist")
        return issues
    symbol = _lookup(observed.component_symbols, reference)
    if symbol != expected_symbol:
        issues.append(f"{reference} symbol is {symbol or '<unknown>'}; expected {expected_symbol}")
    if component.footprint != expected_footprint:
        issues.append(
            f"{reference} footprint is {component.footprint or '<empty>'}; "
            f"expected {expected_footprint}"
        )
    if expected_part_id is not None and component.part_id != expected_part_id:
        issues.append(
            f"{reference} part ID is {component.part_id or '<unknown>'}; expected {expected_part_id}"
        )
    if reference.casefold() in dnp:
        issues.append(f"{reference} is marked DNP but the mapped filter requires it fitted")
    inventory = _lookup(observed.component_pin_numbers, reference)
    if inventory is None:
        issues.append(f"{reference} native symbol pin inventory is unavailable")
    else:
        expected = {pin.rsplit(".", 1)[1].casefold() for pin in expected_pins}
        actual = {str(number).casefold() for number in inventory}
        if actual != expected:
            missing = sorted(expected - actual)
            unlisted = sorted(actual - expected)
            if missing:
                issues.append(
                    f"{reference} mapped pins are missing from native inventory: {missing}"
                )
            if unlisted:
                issues.append(f"{reference} has unmapped native pins: {unlisted}")
    return issues


def _unlisted_parallel_components(
    requirement: RcFilterRequirement,
    observed: NetlistContract,
) -> tuple[str, ...]:
    mapped = {requirement.resistor_reference.casefold(), requirement.capacitor_reference.casefold()}
    dnp = {reference.casefold() for reference in observed.dnp_components}
    relevant_pairs = {
        frozenset((requirement.input_net.casefold(), requirement.filtered_net.casefold())),
        frozenset((requirement.filtered_net.casefold(), requirement.reference_net.casefold())),
        frozenset((requirement.input_net.casefold(), requirement.reference_net.casefold())),
    }
    extras: set[str] = set()
    for resistor in direct_resistors(observed, include_zero_ohm=True, include_device_r_symbol=True):
        if resistor.reference.casefold() in mapped:
            continue
        if (
            frozenset((resistor.first_net.casefold(), resistor.second_net.casefold()))
            in relevant_pairs
        ):
            extras.add(resistor.reference)

    for net in (requirement.input_net, requirement.filtered_net, requirement.reference_net):
        extras.update(
            reference
            for reference in unparsed_resistors_on_net(
                observed,
                net,
                other_nets=frozenset(
                    (requirement.input_net, requirement.filtered_net, requirement.reference_net)
                ),
            )
            if reference.casefold() not in mapped
        )

    for reference in observed.components:
        if (
            reference.casefold() in mapped
            or reference.casefold() in dnp
            or not (
                is_capacitor_reference(reference)
                or is_capacitor_symbol(_lookup(observed.component_symbols, reference) or "")
            )
        ):
            continue
        inventory = _lookup(observed.component_pin_numbers, reference)
        if inventory is None or len(inventory) != 2:
            continue
        assignments = tuple(_pin_nets(observed, f"{reference}.{number}") for number in inventory)
        if any(len(nets) != 1 for nets in assignments):
            continue
        pair = frozenset(nets[0].casefold() for nets in assignments)
        if pair in relevant_pairs:
            extras.add(reference)
    return tuple(sorted(extras, key=str.casefold))


def _entry(requirement: RcFilterRequirement, observed: NetlistContract) -> RcFilterCoverageEntry:
    structural_issues: list[str] = []
    range_issues: list[str] = []
    dnp = {reference.casefold() for reference in observed.dnp_components}
    structural_issues.extend(
        _component_issues(
            observed,
            requirement.resistor_reference,
            requirement.expected_resistor_symbol,
            requirement.expected_resistor_footprint,
            (requirement.resistor_first_pin, requirement.resistor_second_pin),
            dnp,
            requirement.expected_resistor_part_id,
        )
    )
    structural_issues.extend(
        _component_issues(
            observed,
            requirement.capacitor_reference,
            requirement.expected_capacitor_symbol,
            requirement.expected_capacitor_footprint,
            (requirement.capacitor_signal_pin, requirement.capacitor_reference_pin),
            dnp,
            requirement.expected_capacitor_part_id,
        )
    )

    for pin, expected in (
        (requirement.capacitor_signal_pin, requirement.expected_capacitor_signal_function),
        (requirement.capacitor_reference_pin, requirement.expected_capacitor_reference_function),
    ):
        if expected is not None:
            actual = _lookup(observed.pin_functions, pin)
            if actual != expected:
                structural_issues.append(
                    f"{pin} function is {actual or '<unknown>'}; expected {expected}"
                )

    if requirement.expected_capacitor_signal_function is not None:
        for pin, net in (
            (requirement.capacitor_signal_pin, requirement.filtered_net),
            (requirement.capacitor_reference_pin, requirement.reference_net),
        ):
            assigned = _pin_nets(observed, pin)
            if len(assigned) != 1 or assigned[0].casefold() != net.casefold():
                structural_issues.append(f"{pin} must connect to {net} for the reviewed polarity")

    mapped_pins = (
        requirement.resistor_first_pin,
        requirement.resistor_second_pin,
        requirement.capacitor_signal_pin,
        requirement.capacitor_reference_pin,
    )
    pin_nets = {pin: _pin_nets(observed, pin) for pin in mapped_pins}
    for pin, nets in pin_nets.items():
        if len(nets) != 1:
            structural_issues.append(
                f"{pin} is {'unconnected' if not nets else 'assigned to multiple nets'}"
            )
    if all(len(nets) == 1 for nets in pin_nets.values()):
        resistor_nets = {
            pin_nets[requirement.resistor_first_pin][0].casefold(),
            pin_nets[requirement.resistor_second_pin][0].casefold(),
        }
        expected_resistor_nets = {
            requirement.input_net.casefold(),
            requirement.filtered_net.casefold(),
        }
        capacitor_nets = {
            pin_nets[requirement.capacitor_signal_pin][0].casefold(),
            pin_nets[requirement.capacitor_reference_pin][0].casefold(),
        }
        expected_capacitor_nets = {
            requirement.filtered_net.casefold(),
            requirement.reference_net.casefold(),
        }
        if resistor_nets != expected_resistor_nets:
            structural_issues.append(
                f"{requirement.resistor_reference} spans {sorted(resistor_nets)}; "
                f"expected {sorted(expected_resistor_nets)}"
            )
        if capacitor_nets != expected_capacitor_nets:
            structural_issues.append(
                f"{requirement.capacitor_reference} spans {sorted(capacitor_nets)}; "
                f"expected {sorted(expected_capacitor_nets)}"
            )

    extras = _unlisted_parallel_components(requirement, observed)
    if extras:
        structural_issues.append(
            "Unlisted fitted direct passive components touch the mapped filter nodes: "
            + ", ".join(extras)
        )

    resistor: ComponentContract | None = _lookup(
        observed.components, requirement.resistor_reference
    )
    capacitor: ComponentContract | None = _lookup(
        observed.components, requirement.capacitor_reference
    )
    exact_resistance = None if resistor is None else resistance_decimal_ohms(resistor.value)
    resistance = None if exact_resistance is None else float(exact_resistance)
    capacitance = None if capacitor is None else parse_capacitance_pf(capacitor.value)
    if resistance is None or not math.isfinite(resistance) or resistance <= 0:
        structural_issues.append(
            f"{requirement.resistor_reference} value is not a supported positive resistance"
        )
        resistance = None
        exact_resistance = None
    if capacitance is None or not capacitance.is_finite() or capacitance <= 0:
        structural_issues.append(
            f"{requirement.capacitor_reference} value is not a supported positive capacitance"
        )
        capacitance = None

    calculated_corner: float | None = None
    nominal_corner: Decimal | None = None
    corner_minimum: float | None = None
    corner_maximum: float | None = None
    loaded_minimum: float | None = None
    loaded_maximum: float | None = None
    gain_minimum: float | None = None
    gain_maximum: float | None = None
    if exact_resistance is not None and capacitance is not None and not structural_issues:
        try:
            with localcontext() as context:
                context.prec = 50
                corner = Decimal(1) / (_TAU * exact_resistance * capacitance * Decimal("1e-12"))
            as_float = float(corner)
            if math.isfinite(as_float) and as_float > 0:
                calculated_corner = as_float
                nominal_corner = corner
                if (
                    requirement.resistor_tolerance_percent is not None
                    and requirement.capacitor_tolerance_percent is not None
                ):
                    with localcontext() as context:
                        context.prec = 50
                        rt = Decimal(str(requirement.resistor_tolerance_percent)) / 100
                        ct = Decimal(str(requirement.capacitor_tolerance_percent)) / 100
                        low = corner / ((1 + rt) * (1 + ct))
                        high = corner / ((1 - rt) * (1 - ct))
                    corner_minimum, corner_maximum = float(low), float(high)
                    if not (
                        math.isfinite(corner_minimum)
                        and math.isfinite(corner_maximum)
                        and corner_minimum > 0
                    ):
                        corner_minimum = corner_maximum = None
                        structural_issues.append(
                            "RC tolerance corner exceeds supported numeric range"
                        )
                    elif requirement.terminations is None and (
                        low < Decimal(str(requirement.minimum_target_corner_hz))
                        or high > Decimal(str(requirement.maximum_target_corner_hz))
                    ):
                        range_issues.append(
                            f"Calculated tolerance corner is {corner_minimum:g}–{corner_maximum:g} Hz; "
                            f"target is {requirement.minimum_target_corner_hz:g}–{requirement.maximum_target_corner_hz:g} Hz"
                        )
            else:
                structural_issues.append(
                    "Calculated RC corner frequency is not finite and positive"
                )
        except (DecimalException, OverflowError, ValueError):
            structural_issues.append("Could not calculate the mapped RC corner frequency")

    if exact_resistance is not None and not (
        Decimal(str(requirement.minimum_nominal_resistance_ohms))
        <= exact_resistance
        <= Decimal(str(requirement.maximum_nominal_resistance_ohms))
    ):
        range_issues.append(
            f"{requirement.resistor_reference} nominal value is {exact_resistance} Ω; reviewed range is "
            f"{requirement.minimum_nominal_resistance_ohms:g}–"
            f"{requirement.maximum_nominal_resistance_ohms:g} Ω"
        )
    if capacitance is not None and not (
        Decimal(str(requirement.minimum_nominal_capacitance_pf))
        <= capacitance
        <= Decimal(str(requirement.maximum_nominal_capacitance_pf))
    ):
        range_issues.append(
            f"{requirement.capacitor_reference} nominal value is {capacitance:g} pF; "
            f"reviewed range is {requirement.minimum_nominal_capacitance_pf:g}–"
            f"{requirement.maximum_nominal_capacitance_pf:g} pF"
        )
    if (
        nominal_corner is not None
        and calculated_corner is not None
        and requirement.terminations is None
        and not (
            Decimal(str(requirement.minimum_target_corner_hz))
            <= nominal_corner
            <= Decimal(str(requirement.maximum_target_corner_hz))
        )
    ):
        range_issues.append(
            f"Calculated nominal corner is {nominal_corner:.17g} Hz; target is "
            f"{requirement.minimum_target_corner_hz}–"
            f"{requirement.maximum_target_corner_hz} Hz"
        )

    if (
        calculated_corner is not None
        and exact_resistance is not None
        and capacitance is not None
        and requirement.terminations is not None
    ):
        term = requirement.terminations
        try:
            with localcontext() as context:
                context.prec = 50
                rt = Decimal(str(requirement.resistor_tolerance_percent or 0)) / 100
                ct = Decimal(str(requirement.capacitor_tolerance_percent or 0)) / 100
                r, c = exact_resistance, capacitance * Decimal("1e-12")
                series_low = r * (1 - rt) + Decimal(str(term.source_minimum_ohms))
                series_high = r * (1 + rt) + Decimal(str(term.source_maximum_ohms))
                load_low, load_high = (
                    Decimal(str(term.load_minimum_ohms)),
                    Decimal(str(term.load_maximum_ohms)),
                )
                low = (1 / series_high + 1 / load_high) / (_TAU * c * (1 + ct))
                high = (1 / series_low + 1 / load_low) / (_TAU * c * (1 - ct))
                exact_r = Fraction(exact_resistance)
                exact_rt = Fraction(str(requirement.resistor_tolerance_percent or 0)) / 100
                exact_series_low = exact_r * (1 - exact_rt) + Fraction(
                    str(term.source_minimum_ohms)
                )
                exact_series_high = exact_r * (1 + exact_rt) + Fraction(
                    str(term.source_maximum_ohms)
                )
                exact_load_low = Fraction(str(term.load_minimum_ohms))
                exact_load_high = Fraction(str(term.load_maximum_ohms))
                gain_low = exact_load_low / (exact_series_high + exact_load_low)
                gain_high = exact_load_high / (exact_series_low + exact_load_high)
            loaded_minimum, loaded_maximum = float(low), float(high)
            gain_minimum, gain_maximum = float(gain_low), float(gain_high)
            if gain_minimum <= 0 or not math.isfinite(gain_maximum):
                gain_minimum = gain_maximum = None
                structural_issues.append("Loaded RC DC gain exceeds supported numeric range")
            elif (
                requirement.minimum_dc_gain is not None and requirement.maximum_dc_gain is not None
            ):
                if gain_low < Fraction(str(requirement.minimum_dc_gain)) or gain_high > Fraction(
                    str(requirement.maximum_dc_gain)
                ):
                    range_issues.append(
                        f"Calculated DC gain is {gain_minimum:g}–{gain_maximum:g}; target is "
                        f"{requirement.minimum_dc_gain:g}–{requirement.maximum_dc_gain:g}"
                    )
            if not (
                math.isfinite(loaded_minimum)
                and math.isfinite(loaded_maximum)
                and loaded_minimum > 0
            ):
                loaded_minimum = loaded_maximum = None
                structural_issues.append("Loaded RC corner exceeds supported numeric range")
            elif low < Decimal(str(requirement.minimum_target_corner_hz)) or high > Decimal(
                str(requirement.maximum_target_corner_hz)
            ):
                range_issues.append(
                    f"Calculated loaded corner is {loaded_minimum:g}–{loaded_maximum:g} Hz; "
                    f"target is {requirement.minimum_target_corner_hz:g}–{requirement.maximum_target_corner_hz:g} Hz"
                )
        except (DecimalException, OverflowError, ValueError):
            structural_issues.append("Could not calculate the loaded RC corner")

    resistor_power, power_issues, power_valid = evaluate_rc_power_for_filter(
        requirement, exact_resistance, bool(structural_issues)
    )
    if power_issues:
        (range_issues if power_valid else structural_issues).append(power_issues)

    status = "INCOMPLETE" if structural_issues else "OUT_OF_RANGE" if range_issues else "COMPLETE"
    return RcFilterCoverageEntry(
        id=requirement.id,
        resistor_reference=requirement.resistor_reference,
        capacitor_reference=requirement.capacitor_reference,
        status=status,
        input_net=requirement.input_net,
        filtered_net=requirement.filtered_net,
        reference_net=requirement.reference_net,
        resistance_ohms=resistance,
        capacitance_pf=None if capacitance is None else float(capacitance),
        calculated_corner_hz=calculated_corner,
        calculated_corner_minimum_hz=corner_minimum,
        calculated_corner_maximum_hz=corner_maximum,
        resistor_tolerance_percent=requirement.resistor_tolerance_percent,
        capacitor_tolerance_percent=requirement.capacitor_tolerance_percent,
        tolerance_basis=requirement.tolerance_basis,
        terminations=requirement.terminations,
        loaded_corner_minimum_hz=loaded_minimum,
        loaded_corner_maximum_hz=loaded_maximum,
        power_limit=requirement.power_limit,
        calculated_resistor_power_maximum_w=resistor_power,
        loaded_dc_gain_minimum=gain_minimum,
        loaded_dc_gain_maximum=gain_maximum,
        minimum_dc_gain=requirement.minimum_dc_gain,
        maximum_dc_gain=requirement.maximum_dc_gain,
        dc_gain_basis=requirement.dc_gain_basis,
        target_minimum_corner_hz=requirement.minimum_target_corner_hz,
        target_maximum_corner_hz=requirement.maximum_target_corner_hz,
        nominal_resistance_range_ohms=(
            requirement.minimum_nominal_resistance_ohms,
            requirement.maximum_nominal_resistance_ohms,
        ),
        nominal_capacitance_range_pf=(
            requirement.minimum_nominal_capacitance_pf,
            requirement.maximum_nominal_capacitance_pf,
        ),
        pin_nets=pin_nets,
        expected_resistor_part_id=requirement.expected_resistor_part_id,
        expected_capacitor_part_id=requirement.expected_capacitor_part_id,
        resistor_part_id=(
            None
            if requirement.expected_resistor_part_id is None or resistor is None
            else resistor.part_id
        ),
        capacitor_part_id=(
            None
            if requirement.expected_capacitor_part_id is None or capacitor is None
            else capacitor.part_id
        ),
        expected_capacitor_signal_function=requirement.expected_capacitor_signal_function,
        expected_capacitor_reference_function=requirement.expected_capacitor_reference_function,
        capacitor_signal_function=(
            None
            if requirement.expected_capacitor_signal_function is None
            else _lookup(observed.pin_functions, requirement.capacitor_signal_pin)
        ),
        capacitor_reference_function=(
            None
            if requirement.expected_capacitor_reference_function is None
            else _lookup(observed.pin_functions, requirement.capacitor_reference_pin)
        ),
        unlisted_parallel_components=extras,
        basis=requirement.basis,
        issues=(*structural_issues, *range_issues),
    )


def scan_rc_filter_map(
    requirement_map: RcFilterMap,
    observed: NetlistContract,
    netlist_sha256: str,
) -> RcFilterCoverageReport:
    """Compare authored first-order RC filters with source-bound netlist evidence."""
    entries = tuple(_entry(requirement, observed) for requirement in requirement_map.filters)
    return RcFilterCoverageReport(
        status="INCOMPLETE" if any(item.status == "INCOMPLETE" for item in entries) else "COMPLETE",
        netlist_sha256=netlist_sha256,
        entries=entries,
    )
