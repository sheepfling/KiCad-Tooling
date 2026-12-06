"""Typed source evidence for unconfigured native feedback-divider reviews."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .design_lint_power_regulator_feedback_pattern import (
    RegulatorFeedbackDividerPattern,
    regulator_feedback_divider_patterns,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .regulator_feedback_models import RegulatorFeedbackCoverageReport

RULE_ID: DesignLintRuleId = "power.regulator_feedback_map_coverage_missing"


@dataclass(frozen=True, slots=True)
class RegulatorFeedbackCoverageFindingEvidence:
    """A recognized pattern bound to the current native netlist and coverage state."""

    observed: NetlistContract
    feedback_coverage: RegulatorFeedbackCoverageReport
    native_netlist_sha256: Digest
    pattern: RegulatorFeedbackDividerPattern

    def __post_init__(self) -> None:
        if self.feedback_coverage.status != "NOT_REQUESTED":
            raise ValueError("Feedback-map coverage evidence requires an unconfigured map")
        if self.pattern not in regulator_feedback_divider_patterns(self.observed):
            raise ValueError("Feedback-map evidence must match the current native netlist")

    @property
    def projected_evidence(self) -> Mapping[str, tuple[str, ...]]:
        pattern = self.pattern
        return MappingProxyType(
            {
                "component": (pattern.reference,),
                "feedback_pin": (pattern.feedback_pin,),
                "feedback_pin_function": (pattern.feedback_function,),
                "feedback_pin_electrical_type": (pattern.feedback_electrical_type,),
                "output_pin": (pattern.output_pin,),
                "output_pin_function": (pattern.output_function,),
                "output_pin_electrical_type": (pattern.output_electrical_type,),
                "feedback_net": (pattern.feedback_net,),
                "output_net": (pattern.output_net,),
                "reference_net": (pattern.reference_net,),
                "output_resistor": (
                    f"{pattern.output_resistor.reference}={pattern.output_resistor.resistance_ohms:g} ohms",
                ),
                "reference_resistor": (
                    f"{pattern.reference_resistor.reference}={pattern.reference_resistor.resistance_ohms:g} ohms",
                ),
                "feedback_map_status": (self.feedback_coverage.status,),
                "native_netlist_sha256": (self.native_netlist_sha256,),
            }
        )


def project_regulator_feedback_coverage_evidence(
    source: RegulatorFeedbackCoverageFindingEvidence,
) -> CandidateEvidenceProjection:
    """Return stable fields for the review report and fingerprint."""
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence=source.projected_evidence,
    )
