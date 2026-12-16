"""Text evidence for mapped RC filters."""

from .design_lint_report_models import DesignLintReport


def rc_filter_report_lines(report: DesignLintReport) -> list[str]:
    """Render RC coverage, including configured optional limits."""
    lines: list[str] = []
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
        if entry.passband is not None:
            band = entry.passband
            lines.append(
                f"    Passband at {band.frequency_hz:g} Hz: gain minimum "
                f"{entry.calculated_passband_gain_minimum}; target ≥{band.minimum_gain:g}; basis: {band.basis}"
            )
        if entry.stopband is not None:
            stop = entry.stopband
            lines.append(
                f"    Stopband at {stop.frequency_hz:g} Hz: gain maximum "
                f"{entry.calculated_stopband_gain_maximum}; target ≤{stop.maximum_gain:g}; basis: {stop.basis}"
            )
        if entry.settling_budget is not None:
            budget = entry.settling_budget
            lines.append(
                f"    Settling maximum: {entry.calculated_settling_maximum_ns} ns; "
                f"{budget.required_time_constants:g} time constants; budget {budget.maximum_settling_ns:g} ns; "
                f"basis: {budget.basis}"
            )
        if entry.power_limit is not None:
            power = entry.power_limit
            lines.append(
                f"    Resistor DC power maximum: {entry.calculated_resistor_power_maximum_w} W; "
                f"input bound {power.maximum_input_voltage_v:g} V; allowance {power.allowable_w:g} W "
                f"× {power.maximum_utilization_fraction:g}; basis: {power.basis}"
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
    return lines
