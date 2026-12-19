"""Deterministic checks for explicitly mapped first-order RC low-pass filters."""

from __future__ import annotations

import math
from decimal import Decimal, DecimalException, localcontext
from fractions import Fraction

from .capacitance_values import parse_capacitance_pf
from .casefold_mapping_lookup import lookup_unique_casefold as _lookup
from .decimal_calculation import calculation_context
from .netlist_contract_models import ComponentContract, NetlistContract
from .rc_capacitor_voltage import evaluate_rc_capacitor_voltage
from .rc_fault_resistor_stress import rc_fault_resistor_issues, rc_fault_resistor_stress
from .rc_fault_source_current import rc_fault_source_current_bounds, rc_fault_source_current_issue
from .rc_filter_branches import rc_pin_nets, unlisted_rc_components
from .rc_filter_components import rc_filter_component_issues
from .rc_filter_faults import evaluate_rc_faults
from .rc_filter_models import (
    RcFilterCoverageEntry,
    RcFilterCoverageReport,
    RcFilterMap,
    RcFilterRequirement,
)
from .rc_passband import evaluate_rc_passband
from .rc_receiver_load import rc_receiver_load_issues
from .rc_resistor_power import evaluate_rc_power_for_filter
from .rc_settling import evaluate_rc_settling
from .rc_stopband import evaluate_rc_stopband
from .rc_transfer import RC_TAU, RC_TAU_DECIMAL
from .resistor_paths import (
    resistance_decimal_ohms,
)


def _entry(requirement: RcFilterRequirement, observed: NetlistContract) -> RcFilterCoverageEntry:
    structural_issues: list[str] = []
    range_issues: list[str] = []
    dnp = {reference.casefold() for reference in observed.dnp_components}
    structural_issues.extend(
        rc_filter_component_issues(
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
        rc_filter_component_issues(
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
            assigned = rc_pin_nets(observed, pin)
            if len(assigned) != 1 or assigned[0].casefold() != net.casefold():
                structural_issues.append(f"{pin} must connect to {net} for the reviewed polarity")

    mapped_pins = (
        requirement.resistor_first_pin,
        requirement.resistor_second_pin,
        requirement.capacitor_signal_pin,
        requirement.capacitor_reference_pin,
    )
    pin_nets = {pin: rc_pin_nets(observed, pin) for pin in mapped_pins}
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

    if requirement.receiver_load is not None:
        structural_issues.extend(
            rc_receiver_load_issues(
                requirement.receiver_load, requirement.filtered_net, observed, dnp
            )
        )
    extras = unlisted_rc_components(requirement, observed)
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
            with localcontext(calculation_context(50)):
                corner = Decimal(1) / (
                    RC_TAU_DECIMAL * exact_resistance * capacitance * Decimal("1e-12")
                )
            as_float = float(corner)
            if math.isfinite(as_float) and as_float > 0:
                calculated_corner = as_float
                nominal_corner = corner
                if (
                    requirement.resistor_tolerance_percent is not None
                    and requirement.capacitor_tolerance_percent is not None
                ):
                    with localcontext(calculation_context(50)):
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
            with localcontext(calculation_context(50)):
                rt = Decimal(str(requirement.resistor_tolerance_percent or 0)) / 100
                ct = Decimal(str(requirement.capacitor_tolerance_percent or 0)) / 100
                r, c = exact_resistance, capacitance * Decimal("1e-12")
                series_low = r * (1 - rt) + Decimal(str(term.source_minimum_ohms))
                series_high = r * (1 + rt) + Decimal(str(term.source_maximum_ohms))
                load_low, load_high = (
                    Decimal(str(term.load_minimum_ohms)),
                    Decimal(str(term.load_maximum_ohms)),
                )
                low = (1 / series_high + 1 / load_high) / (RC_TAU_DECIMAL * c * (1 + ct))
                high = (1 / series_low + 1 / load_low) / (RC_TAU_DECIMAL * c * (1 - ct))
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
                exact_ct = Fraction(str(requirement.capacitor_tolerance_percent or 0)) / 100
                exact_c = Fraction(capacitance) / 10**12
                exact_low = (1 / exact_series_high + 1 / exact_load_high) / (
                    RC_TAU * exact_c * (1 + exact_ct)
                )
                exact_high = (1 / exact_series_low + 1 / exact_load_low) / (
                    RC_TAU * exact_c * (1 - exact_ct)
                )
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
            elif exact_low < Fraction(
                str(requirement.minimum_target_corner_hz)
            ) or exact_high > Fraction(str(requirement.maximum_target_corner_hz)):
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

    cap_voltage, cap_issue, cap_valid = evaluate_rc_capacitor_voltage(
        requirement, exact_resistance, bool(structural_issues)
    )
    if cap_issue:
        (range_issues if cap_valid else structural_issues).append(cap_issue)
    settling, settling_issue, settling_valid = evaluate_rc_settling(
        requirement, exact_resistance, capacitance, bool(structural_issues)
    )
    if settling_issue:
        (range_issues if settling_valid else structural_issues).append(settling_issue)
    stopband_gain, stopband_issue, stopband_valid = evaluate_rc_stopband(
        requirement, exact_resistance, capacitance, bool(structural_issues)
    )
    if stopband_issue:
        (range_issues if stopband_valid else structural_issues).append(stopband_issue)
    passband_gain, passband_issue, passband_valid = evaluate_rc_passband(
        requirement, exact_resistance, capacitance, bool(structural_issues)
    )
    if passband_issue:
        (range_issues if passband_valid else structural_issues).append(passband_issue)
    fault_results, fault_issue, fault_valid = evaluate_rc_faults(
        requirement,
        None if exact_resistance is None else Fraction(exact_resistance),
        bool(structural_issues),
    )
    if fault_issue:
        (range_issues if fault_valid else structural_issues).append(fault_issue)
    fault_current = None
    if requirement.fault_source_current_limits is not None and fault_results:
        try:
            assert exact_resistance is not None
            assert requirement.resistor_tolerance_percent is not None
            assert requirement.terminations is not None
            assert requirement.fault_limits is not None
            exact_current = rc_fault_source_current_bounds(
                Fraction(exact_resistance),
                requirement.resistor_tolerance_percent,
                requirement.terminations,
                requirement.fault_limits,
            )
            fault_current = tuple(float(value) for value in exact_current)
            issue = rc_fault_source_current_issue(
                exact_current, requirement.fault_source_current_limits
            )
            if issue:
                range_issues.append(issue)
        except (ValueError, OverflowError):
            structural_issues.append("RC fault source current exceeds supported numeric range")
    fault_voltage = fault_power = None
    if requirement.fault_resistor_limits is not None and fault_results:
        try:
            assert exact_resistance is not None
            assert requirement.resistor_tolerance_percent is not None
            assert requirement.terminations is not None
            assert requirement.fault_limits is not None
            voltage, power = rc_fault_resistor_stress(
                Fraction(exact_resistance),
                requirement.resistor_tolerance_percent,
                requirement.terminations,
                requirement.fault_limits,
            )
            fault_voltage, fault_power = float(voltage), float(power)
            range_issues.extend(
                rc_fault_resistor_issues(voltage, power, requirement.fault_resistor_limits)
            )
        except (ValueError, OverflowError):
            structural_issues.append("RC fault resistor stress exceeds supported numeric range")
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
        receiver_load=requirement.receiver_load,
        fault_source_current_limits=requirement.fault_source_current_limits,
        fault_source_current_minimum_a=None if fault_current is None else fault_current[0],
        fault_source_current_maximum_a=None if fault_current is None else fault_current[1],
        fault_resistor_limits=requirement.fault_resistor_limits,
        fault_resistor_voltage_maximum_v=fault_voltage,
        fault_resistor_power_maximum_w=fault_power,
        fault_limits=requirement.fault_limits,
        fault_results=fault_results,
        fault_resistance_decimal_ohms=str(exact_resistance) if fault_results else None,
        loaded_corner_minimum_hz=loaded_minimum,
        loaded_corner_maximum_hz=loaded_maximum,
        passband=requirement.passband,
        calculated_passband_gain_minimum=passband_gain,
        stopband=requirement.stopband,
        calculated_stopband_gain_maximum=stopband_gain,
        settling_budget=requirement.settling_budget,
        calculated_settling_maximum_ns=settling,
        capacitor_voltage_limit=requirement.capacitor_voltage_limit,
        calculated_capacitor_dc_voltage_maximum_v=cap_voltage,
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
