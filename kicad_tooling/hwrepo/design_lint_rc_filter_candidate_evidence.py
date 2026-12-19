"""Typed source evidence and projection for mapped RC-filter findings."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .rc_filter_models import RcFilterCoverageEntry, RcFilterCoverageReport

RULE_ID: DesignLintRuleId = "filter.rc_corner_mismatch"


@dataclass(frozen=True, slots=True)
class RcFilterFindingEvidence:
    """One reviewable RC comparison and its source-bound coverage report."""

    report: RcFilterCoverageReport
    entry: RcFilterCoverageEntry

    def __post_init__(self) -> None:
        if self.report.status not in {"COMPLETE", "INCOMPLETE"}:
            raise ValueError("RC-filter finding evidence requires configured coverage")
        if self.entry not in self.report.entries:
            raise ValueError("RC-filter finding must belong to the source report")
        if self.entry.status == "COMPLETE":
            raise ValueError("Complete RC-filter coverage emits no finding")


def project_rc_filter_evidence(
    source: RcFilterFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project exact mapped RC measurements to the established report fields."""
    entry = source.entry
    calculated = (
        "unavailable"
        if entry.calculated_corner_hz is None
        else f"{entry.calculated_corner_hz:g} Hz"
    )
    resistance = "unavailable" if entry.resistance_ohms is None else f"{entry.resistance_ohms:g} Ω"
    capacitance = "unavailable" if entry.capacitance_pf is None else f"{entry.capacitance_pf:g} pF"
    evidence = {
        "profile": (entry.id,),
        "resistor": (entry.resistor_reference,),
        "capacitor": (entry.capacitor_reference,),
        "input_net": (entry.input_net,),
        "filtered_net": (entry.filtered_net,),
        "reference_net": (entry.reference_net,),
        "pin_nets": tuple(
            f"{pin} -> {', '.join(nets) or 'unconnected'}"
            for pin, nets in sorted(entry.pin_nets.items())
        ),
        "nominal_resistance_ohms": (resistance,),
        "nominal_capacitance_pf": (capacitance,),
        "formula": (entry.formula,),
        "calculated_nominal_corner_hz": (calculated,),
        "target_corner_hz": (
            f"{entry.target_minimum_corner_hz:g}–{entry.target_maximum_corner_hz:g} Hz",
        ),
        "nominal_resistance_range_ohms": (
            (
                f"{entry.nominal_resistance_range_ohms[0]:g}–"
                f"{entry.nominal_resistance_range_ohms[1]:g} Ω"
            ),
        ),
        "nominal_capacitance_range_pf": (
            (
                f"{entry.nominal_capacitance_range_pf[0]:g}–"
                f"{entry.nominal_capacitance_range_pf[1]:g} pF"
            ),
        ),
        "unlisted_parallel_components": entry.unlisted_parallel_components,
        "basis": (entry.basis,),
        "issues": entry.issues,
    }
    if (
        entry.tolerance_basis is not None
        and entry.resistor_tolerance_percent is not None
        and entry.capacitor_tolerance_percent is not None
    ):
        evidence["tolerance_basis"] = (entry.tolerance_basis,)
        evidence["resistor_tolerance_percent"] = (f"{entry.resistor_tolerance_percent:g}%",)
        evidence["capacitor_tolerance_percent"] = (f"{entry.capacitor_tolerance_percent:g}%",)
        evidence["calculated_tolerance_corner_hz"] = (
            "unavailable"
            if entry.calculated_corner_minimum_hz is None
            or entry.calculated_corner_maximum_hz is None
            else f"{entry.calculated_corner_minimum_hz:g}–{entry.calculated_corner_maximum_hz:g} Hz",
        )
    if entry.receiver_load is not None:
        load = entry.receiver_load
        evidence["receiver_load_pin"] = (load.pin,)
        evidence["receiver_load_symbol"] = (load.expected_symbol,)
        evidence["receiver_load_footprint"] = (load.expected_footprint,)
        evidence["receiver_load_function"] = (load.expected_pin_function,)
        evidence["receiver_load_basis"] = (load.basis,)
        if load.expected_part_id is not None:
            evidence["receiver_load_part_id"] = (load.expected_part_id,)
    if entry.terminations is not None:
        term = entry.terminations
        evidence["source_resistance_ohms"] = (
            f"{term.source_minimum_ohms:g}–{term.source_maximum_ohms:g}",
        )
        evidence["load_resistance_ohms"] = (
            f"{term.load_minimum_ohms:g}–{term.load_maximum_ohms:g}",
        )
        evidence["termination_basis"] = (term.basis,)
        evidence["loaded_formula"] = ("1/(2*pi*((Rsource+R)||Rload)*C)",)
        evidence["calculated_loaded_corner_hz"] = (
            "unavailable"
            if entry.loaded_corner_minimum_hz is None or entry.loaded_corner_maximum_hz is None
            else f"{entry.loaded_corner_minimum_hz:g}–{entry.loaded_corner_maximum_hz:g} Hz",
        )
    for label, expected, observed in (
        ("resistor", entry.expected_resistor_part_id, entry.resistor_part_id),
        ("capacitor", entry.expected_capacitor_part_id, entry.capacitor_part_id),
    ):
        if expected is not None:
            evidence[f"expected_{label}_part_id"] = (expected,)
            evidence[f"observed_{label}_part_id"] = (observed or "unknown",)
    if entry.expected_capacitor_signal_function is not None:
        evidence["expected_capacitor_functions"] = (
            entry.expected_capacitor_signal_function,
            str(entry.expected_capacitor_reference_function),
        )
        evidence["observed_capacitor_functions"] = (
            entry.capacitor_signal_function or "unknown",
            entry.capacitor_reference_function or "unknown",
        )
    if entry.dc_gain_basis is not None:
        evidence["dc_gain_basis"] = (entry.dc_gain_basis,)
        evidence["target_dc_gain"] = (f"{entry.minimum_dc_gain}–{entry.maximum_dc_gain}",)
        evidence["calculated_dc_gain"] = (
            f"{entry.loaded_dc_gain_minimum}–{entry.loaded_dc_gain_maximum}",
        )
    if entry.passband is not None:
        passband = entry.passband
        evidence["passband_basis"] = (passband.basis,)
        evidence["passband_frequency_hz"] = (f"{passband.frequency_hz:g}",)
        evidence["passband_minimum_gain"] = (f"{passband.minimum_gain:g}",)
        evidence["calculated_passband_gain_minimum"] = (
            "unavailable"
            if entry.calculated_passband_gain_minimum is None
            else f"{entry.calculated_passband_gain_minimum:g}",
        )
    if entry.stopband is not None:
        stopband = entry.stopband
        evidence["stopband_basis"] = (stopband.basis,)
        evidence["stopband_frequency_hz"] = (f"{stopband.frequency_hz:g}",)
        evidence["stopband_maximum_gain"] = (f"{stopband.maximum_gain:g}",)
        evidence["calculated_stopband_gain_maximum"] = (
            "unavailable"
            if entry.calculated_stopband_gain_maximum is None
            else f"{entry.calculated_stopband_gain_maximum:g}",
        )
    if entry.settling_budget is not None:
        budget = entry.settling_budget
        evidence["settling_basis"] = (budget.basis,)
        evidence["settling_time_constants"] = (f"{budget.required_time_constants:g}",)
        evidence["settling_budget_ns"] = (f"{budget.maximum_settling_ns:g}",)
        evidence["calculated_settling_maximum_ns"] = (
            "unavailable"
            if entry.calculated_settling_maximum_ns is None
            else f"{entry.calculated_settling_maximum_ns:g}",
        )
    if entry.fault_source_current_limits is not None:
        current = entry.fault_source_current_limits
        evidence["fault_source_current_basis"] = (current.basis,)
        evidence["fault_source_current_window_a"] = (
            f"{current.minimum_a:g}–{current.maximum_a:g}",
        )
        if (
            entry.fault_source_current_minimum_a is not None
            and entry.fault_source_current_maximum_a is not None
        ):
            evidence["fault_source_current_a"] = (
                f"{entry.fault_source_current_minimum_a:g}–{entry.fault_source_current_maximum_a:g}",
            )
    if entry.fault_resistor_limits is not None:
        stress = entry.fault_resistor_limits
        evidence["fault_resistor_basis"] = (stress.basis,)
        evidence["fault_resistor_limits"] = (
            (
                f"{stress.maximum_voltage_v:g} V; {stress.maximum_power_w:g} W; "
                f"utilization {stress.maximum_utilization_fraction:g}"
            ),
        )
        if (
            entry.fault_resistor_voltage_maximum_v is not None
            and entry.fault_resistor_power_maximum_w is not None
        ):
            evidence["fault_resistor_stress"] = (
                f"{entry.fault_resistor_voltage_maximum_v:g} V; {entry.fault_resistor_power_maximum_w:g} W",
            )
    if entry.fault_limits is not None:
        limits = entry.fault_limits
        evidence["fault_basis"] = (limits.basis,)
        evidence["fault_output_window_v"] = (
            f"{limits.minimum_output_v:g}–{limits.maximum_output_v:g}",
        )
        evidence["fault_results_v"] = tuple(
            f"{result.fault}: {result.minimum_output_v:g}–{result.maximum_output_v:g}"
            for result in entry.fault_results
        )
    if entry.capacitor_voltage_limit is not None:
        voltage_limit = entry.capacitor_voltage_limit
        evidence["capacitor_voltage_basis"] = (voltage_limit.basis,)
        evidence["capacitor_voltage_allowable_v"] = (f"{voltage_limit.allowable_v:g}",)
        evidence["capacitor_voltage_utilization_limit"] = (
            f"{voltage_limit.maximum_utilization_fraction:g}",
        )
        evidence["capacitor_maximum_input_voltage_v"] = (
            f"{voltage_limit.maximum_input_voltage_v:g}",
        )
        evidence["calculated_capacitor_dc_voltage_maximum_v"] = (
            "unavailable"
            if entry.calculated_capacitor_dc_voltage_maximum_v is None
            else f"{entry.calculated_capacitor_dc_voltage_maximum_v:g}",
        )
    if entry.power_limit is not None:
        limit = entry.power_limit
        evidence["resistor_power_basis"] = (limit.basis,)
        evidence["resistor_power_allowable_w"] = (f"{limit.allowable_w:g}",)
        evidence["resistor_power_utilization_limit"] = (f"{limit.maximum_utilization_fraction:g}",)
        evidence["maximum_input_voltage_v"] = (f"{limit.maximum_input_voltage_v:g}",)
        evidence["calculated_resistor_power_maximum_w"] = (
            "unavailable"
            if entry.calculated_resistor_power_maximum_w is None
            else f"{entry.calculated_resistor_power_maximum_w:g}",
        )
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class RcFilterCandidate(Candidate):
    """RC-filter finding retaining its exact coverage entry and source report."""

    source_evidence: RcFilterFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: RcFilterFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> RcFilterCandidate:
        projection = project_rc_filter_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_rc_filter_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("RC-filter evidence must match its source projection")
