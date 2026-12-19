"""Typed source evidence and projection for regulator-feedback findings."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .regulator_feedback_models import (
    RegulatorFeedbackCoverageEntry,
    RegulatorFeedbackCoverageReport,
)

RULE_ID: DesignLintRuleId = "power.regulator_feedback_mismatch"


@dataclass(frozen=True, slots=True)
class RegulatorFeedbackFindingEvidence:
    """One reviewable divider entry and its complete source-bound report."""

    report: RegulatorFeedbackCoverageReport
    entry: RegulatorFeedbackCoverageEntry

    def __post_init__(self) -> None:
        if self.report.status not in {"COMPLETE", "INCOMPLETE"}:
            raise ValueError("Regulator finding evidence requires configured coverage")
        if self.entry not in self.report.entries:
            raise ValueError("Regulator finding must belong to the source report")
        if self.entry.status == "COMPLETE":
            raise ValueError("Complete regulator feedback coverage emits no finding")


def project_regulator_feedback_evidence(
    source: RegulatorFeedbackFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project the typed divider measurements to the established report fields."""
    entry = source.entry
    calculated = (
        "unavailable"
        if entry.calculated_output_minimum_v is None or entry.calculated_output_maximum_v is None
        else (f"{entry.calculated_output_minimum_v:g}–{entry.calculated_output_maximum_v:g} V")
    )
    feedback_reference_range = (
        f"{entry.feedback_reference_minimum_v:g}–{entry.feedback_reference_maximum_v:g} V"
    )
    target_output_range = f"{entry.target_output_minimum_v:g}–{entry.target_output_maximum_v:g} V"
    evidence = {
        "profile": (entry.id,),
        "regulator": (entry.regulator_reference,),
        "output_net": (entry.output_net,),
        "reference_net": (entry.reference_net,),
        "feedback_net": (entry.feedback_net or "<unresolved>",),
        "pin_nets": tuple(
            f"{pin} -> {', '.join(nets) or 'unconnected'}"
            for pin, nets in sorted(entry.pin_nets.items())
        ),
        "nominal_resistance_ohms": tuple(
            f"{reference}={value:g} Ω"
            for reference, value in sorted(entry.nominal_resistance_ohms.items())
        ),
        "formula": (entry.formula,),
        "feedback_reference_range_v": (feedback_reference_range,),
        "calculated_nominal_output_range_v": (calculated,),
        "target_output_range_v": (target_output_range,),
        "basis": (entry.basis,),
        "issues": entry.issues,
    }
    if entry.resistor_tolerance_percent:
        evidence["calculated_tolerance_output_range_v"] = evidence.pop(
            "calculated_nominal_output_range_v"
        )
        evidence["resistor_tolerance_percent"] = tuple(
            f"{ref}={value:g}%" for ref, value in sorted(entry.resistor_tolerance_percent.items())
        )
        evidence["resistor_tolerance_basis"] = tuple(
            f"{ref}: {basis}" for ref, basis in sorted(entry.resistor_tolerance_basis.items())
        )
    if entry.feedback_input_current is not None:
        current = entry.feedback_input_current
        range_key = (
            "calculated_tolerance_output_range_v"
            if entry.resistor_tolerance_percent
            else "calculated_nominal_output_range_v"
        )
        evidence["calculated_output_range_v"] = evidence.pop(range_key)
        evidence["feedback_input_current_a"] = (f"{current.minimum_a:g}–{current.maximum_a:g} A",)
        evidence["feedback_input_current_basis"] = (current.basis,)
    if entry.power_limits is not None:
        limits = entry.power_limits
        evidence["power_basis"] = (limits.basis,)
        evidence["power_allowable_w"] = (
            f"upper={limits.upper_allowable_w:g}",
            f"lower={limits.lower_allowable_w:g}",
        )
        evidence["power_utilization_limit"] = (f"{limits.maximum_utilization_fraction:g}",)
        evidence["calculated_power_maximum_w"] = tuple(
            f"{role}={value:g}"
            for role, value in (
                ("upper", entry.calculated_upper_power_maximum_w),
                ("lower", entry.calculated_lower_power_maximum_w),
            )
            if value is not None
        )
    if entry.minimum_load is not None:
        load = entry.minimum_load
        evidence["minimum_load_basis"] = (load.basis,)
        if load.maximum_allowed_output_load_a is not None:
            evidence["maximum_allowed_output_load_a"] = (f"{load.maximum_allowed_output_load_a:g}",)
            evidence["maximum_load_basis"] = (load.maximum_load_basis or "<missing>",)
        evidence["external_load_a"] = (
            f"{load.minimum_external_load_a:g}–{load.maximum_external_load_a:g}",
        )
        evidence["required_minimum_output_load_a"] = (f"{load.required_minimum_output_load_a:g}",)
        evidence["calculated_output_load_a"] = (
            ("unavailable",)
            if entry.calculated_output_load_a is None
            else tuple(f"{value:g}" for value in entry.calculated_output_load_a)
        )
    if entry.thermal is not None:
        thermal = entry.thermal
        evidence["thermal_basis"] = (thermal.basis,)
        evidence["thermal_assumptions"] = (
            f"load={thermal.maximum_load_a:g} A",
            f"Iq={thermal.maximum_quiescent_a:g} A",
            f"ambient={thermal.maximum_ambient_c:g} °C",
            f"theta_ja={thermal.maximum_theta_ja_c_per_w:g} °C/W",
            f"junction_limit={thermal.maximum_junction_c:g} °C",
        )
        evidence["calculated_thermal_bounds"] = (
            ("unavailable",)
            if entry.calculated_thermal_bounds is None
            else tuple(f"{value:g}" for value in entry.calculated_thermal_bounds)
        )
    if entry.reverse_bias is not None:
        reverse = entry.reverse_bias
        evidence["reverse_bias_basis"] = (reverse.basis,)
        evidence["off_state_voltage_bounds_v"] = (
            f"output_max={reverse.maximum_off_output_v:g}",
            f"input_min={reverse.minimum_off_input_v:g}",
            f"reverse_limit={reverse.maximum_reverse_voltage_v:g}",
        )
        evidence["calculated_reverse_voltage_v"] = (
            "unavailable"
            if entry.calculated_reverse_voltage_v is None
            else f"{entry.calculated_reverse_voltage_v:g}",
        )
    if entry.headroom is not None:
        headroom = entry.headroom
        evidence["headroom_basis"] = (headroom.basis,)
        if headroom.maximum_operating_input_v is not None:
            evidence["maximum_operating_input_v"] = (f"{headroom.maximum_operating_input_v:g}",)
            evidence["operating_limit_basis"] = (headroom.operating_limit_basis or "<missing>",)
        evidence["input_supply_v"] = (
            f"{headroom.minimum_input_v:g}–{headroom.maximum_input_v:g} V",
        )
        evidence["maximum_dropout_v"] = (f"{headroom.maximum_dropout_v:g}",)
        evidence["required_headroom_margin_v"] = (f"{headroom.required_margin_v:g}",)
        evidence["calculated_headroom_margin_v"] = (
            "unavailable"
            if entry.calculated_headroom_margin_v is None
            else f"{entry.calculated_headroom_margin_v:g}",
        )
    if entry.current_limits is not None:
        limits_i = entry.current_limits
        evidence["branch_current_basis"] = (limits_i.basis,)
        evidence["branch_current_limits_a"] = (
            f"upper={limits_i.upper_minimum_a:g}–{limits_i.upper_maximum_a:g}",
            f"lower={limits_i.lower_minimum_a:g}–{limits_i.lower_maximum_a:g}",
        )
        evidence["calculated_branch_current_a"] = tuple(
            f"{role}={value:g}"
            for role, value in zip(
                ("upper_min", "upper_max", "lower_min", "lower_max"),
                entry.calculated_branch_current_a or (),
                strict=False,
            )
        )
    if entry.voltage_limits is not None:
        voltage = entry.voltage_limits
        evidence["voltage_basis"] = (voltage.basis,)
        evidence["voltage_allowable_v"] = (
            f"upper={voltage.upper_allowable_v:g}",
            f"lower={voltage.lower_allowable_v:g}",
        )
        evidence["voltage_utilization_limit"] = (f"{voltage.maximum_utilization_fraction:g}",)
        evidence["calculated_voltage_maximum_v"] = tuple(
            f"{role}={value:g}"
            for role, value in (
                ("upper", entry.calculated_upper_voltage_maximum_v),
                ("lower", entry.calculated_lower_voltage_maximum_v),
            )
            if value is not None
        )
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class RegulatorFeedbackCandidate(Candidate):
    """Regulator finding that retains the exact comparison and source report."""

    source_evidence: RegulatorFeedbackFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: RegulatorFeedbackFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> RegulatorFeedbackCandidate:
        projection = project_regulator_feedback_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_regulator_feedback_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Regulator evidence must match its source projection")
