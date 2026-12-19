"""Typed evidence projection for source-bound signal-divider findings."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .signal_divider_models import SignalDividerCoverageEntry, SignalDividerCoverageReport

RULE_ID: DesignLintRuleId = "interface.signal_divider_input_range_mismatch"


@dataclass(frozen=True, slots=True)
class SignalDividerFindingEvidence:
    """One noncompliant divider entry and the full source-bound report."""

    report: SignalDividerCoverageReport
    entry: SignalDividerCoverageEntry

    def __post_init__(self) -> None:
        if self.report.status not in {"COMPLETE", "INCOMPLETE"}:
            raise ValueError("Signal-divider finding evidence requires configured coverage")
        if self.entry not in self.report.entries:
            raise ValueError("Signal-divider finding must belong to the source report")
        if self.entry.status == "COMPLETE":
            raise ValueError("Complete signal-divider coverage emits no finding")


def project_signal_divider_evidence(
    source: SignalDividerFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project mapped divider measurements to stable, reviewable evidence fields."""
    entry = source.entry
    calculated = (
        "unavailable"
        if entry.calculated_input_minimum_v is None or entry.calculated_input_maximum_v is None
        else f"{entry.calculated_input_minimum_v:g}–{entry.calculated_input_maximum_v:g} V"
    )
    calculated_tolerance = (
        "not requested"
        if not entry.maximum_tolerance_percent
        else (
            "unavailable"
            if entry.calculated_tolerance_input_minimum_v is None
            or entry.calculated_tolerance_input_maximum_v is None
            else f"{entry.calculated_tolerance_input_minimum_v:g}–"
            f"{entry.calculated_tolerance_input_maximum_v:g} V"
        )
    )
    evidence = {
        "profile": (entry.id,),
        "receiver": (entry.receiver_reference,),
        "source_net": (entry.source_net,),
        "input_net": (entry.input_net,),
        "reference_net": (entry.reference_net,),
        "pin_nets": tuple(
            f"{pin} -> {', '.join(nets) or 'unconnected'}"
            for pin, nets in sorted(entry.pin_nets.items())
        ),
        "nominal_resistance_ohms": tuple(
            f"{reference}={value:g} Ω"
            for reference, value in sorted(entry.nominal_resistance_ohms.items())
        ),
        "maximum_resistor_tolerance": tuple(
            f"{reference}={value:g}% ({entry.tolerance_basis[reference]})"
            for reference, value in sorted(entry.maximum_tolerance_percent.items())
        ),
        "formula": (entry.formula,),
        "source_voltage_range_v": (f"{entry.source_minimum_v:g}–{entry.source_maximum_v:g} V",),
        "calculated_nominal_input_range_v": (calculated,),
        "calculated_tolerance_input_range_v": (calculated_tolerance,),
        "target_input_range_v": (
            f"{entry.target_input_minimum_v:g}–{entry.target_input_maximum_v:g} V",
        ),
        "basis": (entry.basis,),
        "issues": entry.issues,
    }
    if entry.input_current is not None:
        current = entry.input_current
        evidence["input_current_a"] = (f"{current.minimum_a:g}–{current.maximum_a:g} A",)
        evidence["input_current_basis"] = (current.basis,)
        if entry.source_resistance is None:
            evidence["loaded_formula"] = ("Vsource*Rbottom/(Rtop+Rbottom)-Iin*(Rtop||Rbottom)",)
        evidence["calculated_loaded_input_range_v"] = (
            "unavailable"
            if entry.calculated_loaded_input_minimum_v is None
            or entry.calculated_loaded_input_maximum_v is None
            else f"{entry.calculated_loaded_input_minimum_v:g}–{entry.calculated_loaded_input_maximum_v:g} V",
        )
    if entry.source_resistance is not None:
        source_resistance = entry.source_resistance
        evidence["source_resistance_ohms"] = (
            f"{source_resistance.minimum_ohms:g}–{source_resistance.maximum_ohms:g} Ω",
        )
        evidence["source_resistance_basis"] = (source_resistance.basis,)
        evidence["loaded_formula"] = (
            "Vsource*Rbottom/(Rsource+Rtop+Rbottom)-Iin*((Rsource+Rtop)||Rbottom)",
        )
        evidence["calculated_loaded_input_range_v"] = (
            "unavailable"
            if entry.calculated_loaded_input_minimum_v is None
            or entry.calculated_loaded_input_maximum_v is None
            else f"{entry.calculated_loaded_input_minimum_v:g}–"
            f"{entry.calculated_loaded_input_maximum_v:g} V",
        )
    if entry.driving_resistance is not None:
        limit = entry.driving_resistance
        evidence["maximum_driving_resistance_ohms"] = (f"{limit.maximum_ohms:g}",)
        evidence["driving_resistance_basis"] = (limit.basis,)
        evidence["calculated_driving_resistance_ohms"] = (
            "unavailable"
            if entry.calculated_driving_resistance_maximum_ohms is None
            else f"{entry.calculated_driving_resistance_maximum_ohms:g}",
        )
    if entry.acquisition_budget is not None:
        budget = entry.acquisition_budget
        evidence["acquisition_budget"] = (
            (
                f"C={budget.maximum_sampling_capacitance_pf:g} pF; "
                f"Rswitch={budget.maximum_switch_resistance_ohms:g} Ω; "
                f"k={budget.required_time_constants:g}; available={budget.available_acquisition_ns:g} ns"
            ),
        )
        evidence["acquisition_basis"] = (budget.basis,)
        if entry.acquisition_resistor_order is not None:
            evidence["acquisition_resistor_order"] = entry.acquisition_resistor_order
        if budget.maximum_input_step_v is not None and budget.maximum_residual_error_v is not None:
            evidence["acquisition_residual_target"] = (
                f"step={budget.maximum_input_step_v:g} V; residual={budget.maximum_residual_error_v:g} V",
            )
        if budget.adc_resolution_bits is not None and budget.adc_full_scale_v is not None:
            evidence["acquisition_residual_target"] = (
                (
                    f"step={budget.maximum_input_step_v:g} V; half LSB of "
                    f"{budget.adc_resolution_bits}-bit {budget.adc_full_scale_v:g} V full scale"
                ),
            )
        evidence["required_acquisition_ns"] = (
            "unavailable"
            if entry.calculated_acquisition_required_ns is None
            else f"{entry.calculated_acquisition_required_ns:g}",
        )
    if entry.unmodeled_tap_peers:
        evidence["unmodeled_tap_peers"] = entry.unmodeled_tap_peers
    if entry.unmodeled_capacitors:
        evidence["unmodeled_input_capacitors"] = entry.unmodeled_capacitors
    if entry.source_load_limits is not None:
        limits = entry.source_load_limits
        evidence["source_load_basis"] = (limits.basis,)
        evidence["source_load_window_a"] = (f"{limits.minimum_a:g}–{limits.maximum_a:g}",)
        if (
            entry.calculated_source_current_minimum_a is not None
            and entry.calculated_source_current_maximum_a is not None
        ):
            evidence["source_current_a"] = (
                f"{entry.calculated_source_current_minimum_a:g}–{entry.calculated_source_current_maximum_a:g}",
            )
    if entry.fault_limits is not None:
        limits = entry.fault_limits
        evidence["fault_window_basis"] = (limits.basis,)
        evidence["fault_window_v"] = (f"{limits.minimum_input_v:g}–{limits.maximum_input_v:g}",)
        evidence["single_fault_voltage_v"] = tuple(
            f"{result.fault}: {result.minimum_input_v:g}–{result.maximum_input_v:g}"
            for result in entry.fault_results
        )
    if entry.lower_clamp is not None:
        lower = entry.lower_clamp
        evidence["lower_clamp_basis"] = (lower.basis,)
        evidence["lower_clamp_limits"] = (
            f"below reference {lower.clamp_below_reference_v:g} V; maximum injection {lower.maximum_injection_a:g} A",
        )
        evidence["lower_clamp_current_a"] = (
            "unavailable"
            if entry.calculated_lower_clamp_current_a is None
            else f"{entry.calculated_lower_clamp_current_a:g}",
        )
    if entry.upper_clamp is not None:
        clamp = entry.upper_clamp
        evidence["upper_clamp_basis"] = (clamp.basis,)
        evidence["upper_clamp_limits"] = (
            f"minimum clamp {clamp.minimum_clamp_v:g} V; maximum injection {clamp.maximum_injection_a:g} A",
        )
        evidence["upper_clamp_current_a"] = (
            "unavailable"
            if entry.calculated_upper_clamp_current_a is None
            else f"{entry.calculated_upper_clamp_current_a:g}",
        )
    if entry.voltage_limits is not None:
        voltage = entry.voltage_limits
        evidence["voltage_limits_v"] = (
            f"upper={voltage.upper_allowable_v:g}; lower={voltage.lower_allowable_v:g}",
        )
        evidence["voltage_utilization_fraction"] = (f"{voltage.maximum_utilization_fraction:g}",)
        evidence["voltage_basis"] = (voltage.basis,)
        evidence["calculated_voltage_maximum_v"] = (
            "unavailable"
            if entry.calculated_upper_voltage_maximum_v is None
            or entry.calculated_lower_voltage_maximum_v is None
            else f"upper={entry.calculated_upper_voltage_maximum_v:g}; "
            f"lower={entry.calculated_lower_voltage_maximum_v:g}",
        )
    if entry.power_limits is not None:
        limits = entry.power_limits
        evidence["power_limits_w"] = (
            f"upper={limits.upper_allowable_w:g}; lower={limits.lower_allowable_w:g}",
        )
        evidence["power_utilization_fraction"] = (f"{limits.maximum_utilization_fraction:g}",)
        evidence["power_basis"] = (limits.basis,)
        evidence["calculated_power_maximum_w"] = (
            "unavailable"
            if entry.calculated_upper_power_maximum_w is None
            or entry.calculated_lower_power_maximum_w is None
            else f"upper={entry.calculated_upper_power_maximum_w:g}; "
            f"lower={entry.calculated_lower_power_maximum_w:g}",
        )
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class SignalDividerCandidate(Candidate):
    """Signal-divider finding retaining its exact comparison report."""

    source_evidence: SignalDividerFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: SignalDividerFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> SignalDividerCandidate:
        projection = project_signal_divider_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_signal_divider_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Signal-divider evidence must match its source projection")
