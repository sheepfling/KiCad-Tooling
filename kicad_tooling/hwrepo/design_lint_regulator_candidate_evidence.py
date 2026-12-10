"""Typed source evidence and projection for regulator-feedback findings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import NotRequired, TypedDict, cast

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .finding_evidence import FindingEvidence
from .regulator_feedback_models import (
    RegulatorFeedbackCoverageEntry,
    RegulatorFeedbackCoverageReport,
)

RULE_ID: DesignLintRuleId = "power.regulator_feedback_mismatch"


class RegulatorFeedbackEvidenceFields(TypedDict):
    """Stable finding fields projected from one regulator coverage entry."""

    profile: tuple[str, ...]
    regulator: tuple[str, ...]
    output_net: tuple[str, ...]
    reference_net: tuple[str, ...]
    feedback_net: tuple[str, ...]
    pin_nets: tuple[str, ...]
    nominal_resistance_ohms: tuple[str, ...]
    formula: tuple[str, ...]
    feedback_reference_range_v: tuple[str, ...]
    calculated_nominal_output_range_v: tuple[str, ...]
    target_output_range_v: tuple[str, ...]
    basis: tuple[str, ...]
    issues: tuple[str, ...]
    maximum_tolerance_percent: NotRequired[tuple[str, ...]]
    tolerance_basis: NotRequired[tuple[str, ...]]
    calculated_tolerance_output_range_v: NotRequired[tuple[str, ...]]
    resistor_temperature_requirements: NotRequired[tuple[str, ...]]
    temperature_coefficient_basis: NotRequired[tuple[str, ...]]
    resistor_temperature_basis: NotRequired[tuple[str, ...]]
    calculated_temperature_corner_output_range_v: NotRequired[tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class RegulatorFeedbackFindingEvidence:
    """One reviewable divider entry and its complete source-bound report."""

    report: RegulatorFeedbackCoverageReport
    entry: RegulatorFeedbackCoverageEntry

    def __post_init__(self) -> None:
        if self.report.status not in {"COMPLETE", "INCOMPLETE"}:
            raise ValueError("Regulator finding evidence requires configured coverage")
        if not any(candidate is self.entry for candidate in self.report.entries):
            raise ValueError("Regulator finding must be the exact entry from its source report")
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
    tolerance_output_range = (
        "unavailable"
        if entry.calculated_tolerance_output_minimum_v is None
        or entry.calculated_tolerance_output_maximum_v is None
        else (
            f"{entry.calculated_tolerance_output_minimum_v:g}–"
            f"{entry.calculated_tolerance_output_maximum_v:g} V"
        )
    )
    temperature_corner_output_range = (
        "unavailable"
        if entry.calculated_temperature_corner_output_minimum_v is None
        or entry.calculated_temperature_corner_output_maximum_v is None
        else (
            f"{entry.calculated_temperature_corner_output_minimum_v:g}–"
            f"{entry.calculated_temperature_corner_output_maximum_v:g} V"
        )
    )
    evidence: RegulatorFeedbackEvidenceFields = {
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
    if entry.maximum_tolerance_percent:
        evidence.update(
            {
                "maximum_tolerance_percent": tuple(
                    f"{reference}={value:g}%"
                    for reference, value in sorted(entry.maximum_tolerance_percent.items())
                ),
                "tolerance_basis": tuple(
                    f"{reference}: {basis}"
                    for reference, basis in sorted(entry.tolerance_basis.items())
                ),
                "calculated_tolerance_output_range_v": (tolerance_output_range,),
            }
        )
    if entry.resistor_temperature_requirements:
        evidence.update(
            {
                "resistor_temperature_requirements": tuple(
                    f"{reference}: max |TCR|={requirement.maximum_absolute_temperature_coefficient_ppm_per_c:g} ppm/°C; "
                    f"resistor={requirement.minimum_resistor_temperature_c:g}–"
                    f"{requirement.maximum_resistor_temperature_c:g} °C from "
                    f"{requirement.reference_temperature_c:g} °C"
                    for reference, requirement in sorted(
                        entry.resistor_temperature_requirements.items()
                    )
                ),
                "temperature_coefficient_basis": tuple(
                    f"{reference}: {requirement.temperature_coefficient_basis}"
                    for reference, requirement in sorted(
                        entry.resistor_temperature_requirements.items()
                    )
                ),
                "resistor_temperature_basis": tuple(
                    f"{reference}: {requirement.resistor_temperature_basis}"
                    for reference, requirement in sorted(
                        entry.resistor_temperature_requirements.items()
                    )
                ),
                "calculated_temperature_corner_output_range_v": (temperature_corner_output_range,),
            }
        )
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence=cast(FindingEvidence, evidence),
    )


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
