"""Format authored electrical-map and heuristic coverage evidence."""

from __future__ import annotations

from .design_lint_report_models import DesignLintReport
from .i2c_addressing import format_i2c_address


def contract_coverage_report_lines(report: DesignLintReport) -> list[str]:
    """Render interface, analog, and electrical-contract coverage sections."""
    lines: list[str] = []
    address_coverage = report.i2c_address_coverage

    lines.append(f"I2C address-map coverage: {address_coverage.status}")

    if address_coverage.netlist_sha256 is not None:
        lines.append(f"  Native netlist SHA-256: {address_coverage.netlist_sha256}")

    lines.append(f"  Scope: {address_coverage.scope}")

    for entry in address_coverage.entries:
        lines.append(
            f"  {entry.status} responder {entry.reference} on {entry.segment_id}: "
            f"expected {format_i2c_address(entry.expected_address)}, "
            f"observed {format_i2c_address(entry.observed_address)}"
        )
        lines.append(
            f"    Symbol: {entry.observed_symbol or 'unknown'} (expected {entry.expected_symbol})"
        )
        lines.append(f"    SDA: {entry.sda_pin} -> {', '.join(entry.sda_nets) or '<unconnected>'}")
        lines.append(f"    SCL: {entry.scl_pin} -> {', '.join(entry.scl_nets) or '<unconnected>'}")
        lines.append(f"    Basis: {entry.basis}")
        for bit in entry.address_bits:
            value = "unknown" if bit.resolved_value is None else str(bit.resolved_value)
            lines.append(
                f"    Address bit {bit.bit}: {bit.pin} ({bit.observed_function or 'unknown'}), "
                f"nets={', '.join(bit.nets) or '<unconnected>'}, value={value}"
            )
        for issue in entry.issues:
            lines.append(f"    Issue: {issue}")

    for issue in address_coverage.issues:
        lines.append(f"  Coverage issue: {issue}")

    if address_coverage.issue is not None:
        lines.append(f"  Coverage issue: {address_coverage.issue}")

    control_bias = report.control_input_bias_coverage

    covered_control_bias = sum(entry.status == "COVERED" for entry in control_bias.entries)

    lines.append(
        "Control-input bias heuristic coverage: "
        f"{control_bias.status} ({covered_control_bias}/"
        f"{len(control_bias.entries)} candidate nets covered)"
    )

    if control_bias.source_path is not None:
        lines.append(
            f"  Electrical contract: {control_bias.source_path} "
            f"(SHA-256 {control_bias.source_sha256})"
        )

    if control_bias.netlist_sha256 is not None:
        lines.append(f"  Native netlist SHA-256: {control_bias.netlist_sha256}")

    for entry in control_bias.entries:
        pins = ", ".join(entry.control_pins)
        lines.append(f"  {entry.status} {entry.net}: {pins}")
        if entry.signal_id is not None:
            lines.append(
                f"    Requirement: {entry.signal_id}; bias={entry.bias_mode}; "
                f"basis={entry.bias_basis}"
            )
            if entry.bias_reason is not None:
                lines.append(f"    Decision: {entry.bias_reason}")
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if control_bias.issue is not None:
        lines.append(f"  Coverage issue: {control_bias.issue}")

    i2c_pullup_coverage = report.i2c_pullup_heuristic_coverage

    covered_i2c_pullups = sum(entry.status == "COVERED" for entry in i2c_pullup_coverage.entries)

    lines.append(
        "I2C pull-up heuristic coverage: "
        f"{i2c_pullup_coverage.status} ({covered_i2c_pullups}/"
        f"{len(i2c_pullup_coverage.entries)} candidate pairs covered)"
    )

    if i2c_pullup_coverage.source_path is not None:
        lines.append(
            f"  Electrical contract: {i2c_pullup_coverage.source_path} "
            f"(SHA-256 {i2c_pullup_coverage.source_sha256})"
        )

    if i2c_pullup_coverage.netlist_sha256 is not None:
        lines.append(f"  Native netlist SHA-256: {i2c_pullup_coverage.netlist_sha256}")

    for entry in i2c_pullup_coverage.entries:
        lines.append(
            f"  {entry.status} SDA {entry.sda_net} / SCL {entry.scl_net}; "
            f"missing heuristic paths: {', '.join(entry.missing_lines)}"
        )
        if entry.bus_id is not None:
            lines.append(f"    Requirement: {entry.bus_id}; checks: {', '.join(entry.check_ids)}")
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    covered_i2c_voltage = sum(
        entry.status == "COVERED" for entry in i2c_pullup_coverage.voltage_entries
    )
    lines.append(
        "I2C pull-up input-limit coverage: "
        f"{covered_i2c_voltage}/{len(i2c_pullup_coverage.voltage_entries)} line reviews covered"
    )
    for entry in i2c_pullup_coverage.voltage_entries:
        lines.append(
            f"  {entry.status} {entry.line} {entry.signal_net} pulled up to "
            f"{', '.join(entry.pullup_rails)}; fitted endpoint pins: "
            f"{', '.join(entry.endpoint_pins)}"
        )
        if entry.bus_id is not None:
            lines.append(f"    Requirement: {entry.bus_id}")
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if i2c_pullup_coverage.issue is not None:
        lines.append(f"  Coverage issue: {i2c_pullup_coverage.issue}")

    protection_coverage = report.external_protection_coverage

    lines.append(f"External-protection coverage: {protection_coverage.status}")

    if protection_coverage.netlist_sha256 is not None:
        lines.append(f"  Native netlist SHA-256: {protection_coverage.netlist_sha256}")

    if protection_coverage.electrical_contract_path is not None:
        lines.append(
            "  Existing electrical contract: "
            f"{protection_coverage.electrical_contract_path} "
            f"({protection_coverage.electrical_contract_sha256 or 'unavailable'})"
        )

    lines.append(f"  Scope: {protection_coverage.scope}")

    for entry in protection_coverage.entries:
        signal = f" ({entry.interface_signal})" if entry.interface_signal is not None else ""
        net = f" -> {entry.signal_net}" if entry.signal_net is not None else ""
        lines.append(f"  {entry.status} {entry.connector_pin}{signal}{net}")
        if entry.basis is not None:
            lines.append(f"    Basis: {entry.basis}")
        if entry.device_references:
            lines.append(f"    Devices: {', '.join(entry.device_references)}")
        for issue in entry.issues:
            lines.append(f"    Issue: {issue}")

    if protection_coverage.issue is not None:
        lines.append(f"  Coverage issue: {protection_coverage.issue}")

    crystal_coverage = report.crystal_network_coverage

    lines.append(f"Crystal load-network coverage: {crystal_coverage.status}")

    if crystal_coverage.netlist_sha256 is not None:
        lines.append(f"  Native netlist SHA-256: {crystal_coverage.netlist_sha256}")

    lines.append(f"  Scope: {crystal_coverage.scope}")

    for entry in crystal_coverage.entries:
        lines.append(
            f"  {entry.status} oscillator {entry.oscillator_reference}, "
            f"resonator {entry.resonator_reference}, "
            f"load caps {', '.join(entry.load_capacitor_references)}"
        )
        for pin, nets in sorted(entry.node_nets.items()):
            lines.append(f"    {pin}: {', '.join(nets) or '<unconnected>'}")
        for reference, pin_nets in sorted(entry.extra_capacitor_pin_nets.items()):
            lines.append(f"    Potential extra capacitor {reference}: {', '.join(pin_nets)}")
        for reference, value in sorted(entry.capacitance_pf.items()):
            lines.append(f"    {reference}: {value:g} pF nominal")
        lines.append(f"    Formula: {entry.formula}")
        for reference, value in sorted(entry.capacitor_tolerance_percent.items()):
            lines.append(
                f"    {reference} tolerance: {value:g}%; "
                f"basis: {entry.capacitor_tolerance_basis[reference]}"
            )
        if (
            entry.calculated_minimum_load_pf is not None
            and entry.calculated_maximum_load_pf is not None
        ):
            lines.append(
                "    Calculated nominal load: "
                f"{entry.calculated_minimum_load_pf:g}–"
                f"{entry.calculated_maximum_load_pf:g} pF; target "
                f"{entry.target_minimum_load_pf:g}–{entry.target_maximum_load_pf:g} pF"
            )
        stray_range = (
            f"{entry.minimum_stray_capacitance_pf:g}–{entry.maximum_stray_capacitance_pf:g} pF"
        )
        lines.append(f"    Stray capacitance assumption: {stray_range}")
        lines.append(f"    Basis: {entry.basis}")
        for issue in entry.issues:
            lines.append(f"    Issue: {issue}")

    if crystal_coverage.issue is not None:
        lines.append(f"  Coverage issue: {crystal_coverage.issue}")

    feedback_coverage = report.regulator_feedback_coverage

    lines.append(f"Regulator feedback coverage: {feedback_coverage.status}")

    if feedback_coverage.netlist_sha256 is not None:
        lines.append(f"  Native netlist SHA-256: {feedback_coverage.netlist_sha256}")

    lines.append(f"  Scope: {feedback_coverage.scope}")

    for entry in feedback_coverage.entries:
        lines.append(
            f"  {entry.status} regulator {entry.regulator_reference} "
            f"(profile {entry.id}), output {entry.output_net}, reference {entry.reference_net}"
        )
        lines.append(f"    Feedback net: {entry.feedback_net or '<unresolved>'}")
        for pin, nets in sorted(entry.pin_nets.items()):
            lines.append(f"    {pin}: {', '.join(nets) or '<unconnected>'}")
        for reference, value in sorted(entry.nominal_resistance_ohms.items()):
            lines.append(f"    {reference}: {value:g} Ω nominal")
        lines.append(f"    Formula: {entry.formula}")
        if entry.feedback_input_current is not None:
            current = entry.feedback_input_current
            lines.append(
                f"    FB input current (into pin): {current.minimum_a:g}–{current.maximum_a:g} A; "
                f"basis: {current.basis}"
            )
        if (
            entry.calculated_output_minimum_v is not None
            and entry.calculated_output_maximum_v is not None
        ):
            lines.append(
                (
                    "    Calculated output: "
                    if entry.feedback_input_current is not None
                    else "    Calculated nominal output: "
                )
                + f"{entry.calculated_output_minimum_v:g}–"
                f"{entry.calculated_output_maximum_v:g} V; target "
                f"{entry.target_output_minimum_v:g}–{entry.target_output_maximum_v:g} V"
            )
        lines.append(
            "    Feedback-reference range: "
            f"{entry.feedback_reference_minimum_v:g}–"
            f"{entry.feedback_reference_maximum_v:g} V"
        )
        lines.append(f"    Basis: {entry.basis}")
        for issue in entry.issues:
            lines.append(f"    Issue: {issue}")

    if feedback_coverage.issue is not None:
        lines.append(f"  Coverage issue: {feedback_coverage.issue}")

    divider_coverage = report.signal_divider_coverage
    lines.append(f"Signal-divider coverage: {divider_coverage.status}")
    if divider_coverage.netlist_sha256 is not None:
        lines.append(f"  Native netlist SHA-256: {divider_coverage.netlist_sha256}")
    lines.append(f"  Scope: {divider_coverage.scope}")
    for entry in divider_coverage.entries:
        lines.append(
            f"  {entry.status} divider {entry.id} on {entry.receiver_reference}: "
            f"{entry.source_net} -> {entry.input_net} -> {entry.reference_net}"
        )
        for pin, nets in sorted(entry.pin_nets.items()):
            lines.append(f"    {pin}: {', '.join(nets) or '<unconnected>'}")
        for reference, value in sorted(entry.nominal_resistance_ohms.items()):
            lines.append(f"    {reference}: {value:g} Ω nominal")
        if (
            entry.calculated_input_minimum_v is not None
            and entry.calculated_input_maximum_v is not None
        ):
            lines.append(
                "    Calculated nominal input: "
                f"{entry.calculated_input_minimum_v:g}–{entry.calculated_input_maximum_v:g} V; "
                f"target {entry.target_input_minimum_v:g}–{entry.target_input_maximum_v:g} V"
            )
        lines.append(f"    Source range: {entry.source_minimum_v:g}–{entry.source_maximum_v:g} V")
        lines.append(f"    Formula: {entry.formula}")
        lines.append(f"    Basis: {entry.basis}")
        if entry.unmodeled_capacitors:
            lines.append("    Unmodeled input capacitors: " + ", ".join(entry.unmodeled_capacitors))
        if entry.power_limits is not None:
            limits = entry.power_limits
            lines.append(
                f"    Power allowances: upper={limits.upper_allowable_w:g} W, "
                f"lower={limits.lower_allowable_w:g} W; utilization "
                f"{limits.maximum_utilization_fraction:g}; basis: {limits.basis}"
            )
            if (
                entry.calculated_upper_power_maximum_w is not None
                and entry.calculated_lower_power_maximum_w is not None
            ):
                lines.append(
                    f"    Maximum dissipation: upper={entry.calculated_upper_power_maximum_w:g} W, "
                    f"lower={entry.calculated_lower_power_maximum_w:g} W"
                )
        if entry.acquisition_budget is not None:
            budget = entry.acquisition_budget
            lines.append(
                f"    Acquisition budget: {budget.available_acquisition_ns:g} ns; "
                f"C={budget.maximum_sampling_capacitance_pf:g} pF; "
                f"Rswitch={budget.maximum_switch_resistance_ohms:g} Ω; "
                f"k={budget.required_time_constants:g}; basis: {budget.basis}"
            )
            if entry.calculated_acquisition_required_ns is not None:
                lines.append(
                    f"    Required acquisition: {entry.calculated_acquisition_required_ns:g} ns"
                )
        if entry.driving_resistance is not None:
            limit = entry.driving_resistance
            lines.append(
                f"    Maximum driving resistance: {limit.maximum_ohms:g} Ω; basis: {limit.basis}"
            )
            if entry.calculated_driving_resistance_maximum_ohms is not None:
                lines.append(
                    f"    Calculated maximum driving resistance: "
                    f"{entry.calculated_driving_resistance_maximum_ohms:g} Ω"
                )
        if entry.source_resistance is not None:
            source = entry.source_resistance
            lines.append(
                f"    Source resistance: {source.minimum_ohms:g}–{source.maximum_ohms:g} Ω; "
                f"basis: {source.basis}"
            )
            if (
                entry.calculated_loaded_input_minimum_v is not None
                and entry.calculated_loaded_input_maximum_v is not None
            ):
                lines.append(
                    f"    Calculated source loaded input: {entry.calculated_loaded_input_minimum_v:g}–"
                    f"{entry.calculated_loaded_input_maximum_v:g} V"
                )
        if entry.input_current is not None:
            current = entry.input_current
            if entry.source_resistance is None:
                lines.append(
                    "    Loaded formula: Vsource*Rbottom/(Rtop+Rbottom)-Iin*(Rtop||Rbottom)"
                )
            lines.append(
                f"    Receiver current (into pin): {current.minimum_a:g}–{current.maximum_a:g} A; "
                f"basis: {current.basis}"
            )
            if (
                entry.calculated_loaded_input_minimum_v is not None
                and entry.calculated_loaded_input_maximum_v is not None
            ):
                lines.append(
                    f"    Calculated loaded input: {entry.calculated_loaded_input_minimum_v:g}–"
                    f"{entry.calculated_loaded_input_maximum_v:g} V"
                )
        for issue in entry.issues:
            lines.append(f"    Issue: {issue}")
    if divider_coverage.issue is not None:
        lines.append(f"  Coverage issue: {divider_coverage.issue}")

    filter_coverage = report.rc_filter_coverage

    lines.append(f"RC filter coverage: {filter_coverage.status}")

    if filter_coverage.netlist_sha256 is not None:
        lines.append(f"  Native netlist SHA-256: {filter_coverage.netlist_sha256}")

    lines.append(f"  Scope: {filter_coverage.scope}")

    for entry in filter_coverage.entries:
        lines.append(
            f"  {entry.status} filter {entry.id}: {entry.resistor_reference} + "
            f"{entry.capacitor_reference}, {entry.input_net} -> {entry.filtered_net} "
            f"referenced to {entry.reference_net}"
        )
        for pin, nets in sorted(entry.pin_nets.items()):
            lines.append(f"    {pin}: {', '.join(nets) or '<unconnected>'}")
        if entry.resistance_ohms is not None:
            lines.append(f"    {entry.resistor_reference}: {entry.resistance_ohms:g} Ω nominal")
        if entry.capacitance_pf is not None:
            lines.append(f"    {entry.capacitor_reference}: {entry.capacitance_pf:g} pF nominal")
        lines.append(f"    Formula: {entry.formula}")
        if entry.calculated_corner_hz is not None:
            lines.append(
                f"    Calculated nominal corner: {entry.calculated_corner_hz:g} Hz; "
                f"target {entry.target_minimum_corner_hz:g}–"
                f"{entry.target_maximum_corner_hz:g} Hz"
            )
        if entry.tolerance_basis is not None:
            lines.append(
                f"    R/C tolerances: {entry.resistor_tolerance_percent}% / "
                f"{entry.capacitor_tolerance_percent}%; basis: {entry.tolerance_basis}"
            )
            if (
                entry.calculated_corner_minimum_hz is not None
                and entry.calculated_corner_maximum_hz is not None
            ):
                lines.append(
                    f"    Calculated tolerance corner: {entry.calculated_corner_minimum_hz:g}–"
                    f"{entry.calculated_corner_maximum_hz:g} Hz"
                )
        if entry.terminations is not None:
            term = entry.terminations
            lines.append(
                f"    Source resistance: {term.source_minimum_ohms:g}–{term.source_maximum_ohms:g} Ω; "
                f"load: {term.load_minimum_ohms:g}–{term.load_maximum_ohms:g} Ω; basis: {term.basis}"
            )
            if (
                entry.loaded_corner_minimum_hz is not None
                and entry.loaded_corner_maximum_hz is not None
            ):
                lines.append(
                    f"    Calculated loaded corner: {entry.loaded_corner_minimum_hz:g}–"
                    f"{entry.loaded_corner_maximum_hz:g} Hz"
                )
        if entry.capacitor_voltage_limit is not None:
            limit = entry.capacitor_voltage_limit
            lines.append(
                f"    Capacitor DC voltage maximum: {entry.calculated_capacitor_dc_voltage_maximum_v}; "
                f"input bound: {limit.maximum_input_voltage_v:g} V; allowance: "
                f"{limit.allowable_v:g} V × {limit.maximum_utilization_fraction:g}; basis: {limit.basis}"
            )
        if entry.dc_gain_basis is not None:
            lines.append(
                f"    Calculated DC gain: {entry.loaded_dc_gain_minimum}–{entry.loaded_dc_gain_maximum}; "
                f"target {entry.minimum_dc_gain}–{entry.maximum_dc_gain}; basis: {entry.dc_gain_basis}"
            )
        if entry.unlisted_parallel_components:
            lines.append(
                "    Unlisted parallel components: " + ", ".join(entry.unlisted_parallel_components)
            )
        lines.append(f"    Basis: {entry.basis}")
        for issue in entry.issues:
            lines.append(f"    Issue: {issue}")

    if filter_coverage.issue is not None:
        lines.append(f"  Coverage issue: {filter_coverage.issue}")

    distribution = report.connector_return_distribution

    lines.append(f"Connector return-distribution coverage: {distribution.status}")

    if distribution.netlist_sha256 is not None:
        lines.append(f"  Native netlist SHA-256: {distribution.netlist_sha256}")

    if distribution.interface_catalog_sha256 is not None:
        lines.append(f"  Interface catalog SHA-256: {distribution.interface_catalog_sha256}")

    lines.append(f"  Scope: {distribution.scope}")

    for entry in distribution.entries:
        lines.append(
            f"  {entry.status} profile {entry.id}: connector "
            f"{entry.connector_reference or '<unbound>'}, interface {entry.interface_id}"
        )
        lines.append(
            f"    Signal contacts: {entry.signal_pin_count}; return contacts: "
            f"{entry.return_pin_count}; required returns at threshold: "
            f"{entry.required_return_pin_count}"
        )
        ratio = (
            "undefined (no return contacts)"
            if entry.signal_to_return_ratio is None
            else f"{entry.signal_to_return_ratio:g} signals per return"
        )
        lines.append(
            f"    Ratio: {ratio}; scope minimum: {entry.minimum_signal_pin_count} signals; "
            f"maximum: {entry.maximum_signal_to_return_ratio:g}"
        )
        for role, pin_map in (
            ("signal", entry.signal_pin_map),
            ("return", entry.return_pin_map),
            ("supply", entry.supply_pin_map),
            ("shield", entry.shield_pin_map),
            ("other", entry.other_pin_map),
            ("unclassified", entry.unclassified_pin_map),
        ):
            if pin_map:
                pins = ", ".join(f"{number}->{pin}" for number, pin in sorted(pin_map.items()))
                lines.append(f"    {role.title()} pins: {pins}")
        lines.append(f"    Basis: {entry.basis}")
        for issue in entry.issues:
            lines.append(f"    Issue: {issue}")

    if distribution.issue is not None:
        lines.append(f"  Coverage issue: {distribution.issue}")
    return lines
