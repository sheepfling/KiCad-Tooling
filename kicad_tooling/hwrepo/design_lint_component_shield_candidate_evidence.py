"""Typed candidate evidence for unassigned component shield pins."""

from __future__ import annotations

from dataclasses import dataclass

from .component_unconnected_shield_pins import UnconnectedComponentShieldPin
from .design_lint_types import Candidate, CandidateEvidenceProjection


def project_component_shield_pin_evidence(
    source: UnconnectedComponentShieldPin,
) -> CandidateEvidenceProjection:
    """Project one source pin into stable native-netlist evidence fields."""
    return CandidateEvidenceProjection(
        rule_id="component.unconnected_shield_pin",
        evidence={
            "symbol": (source.symbol,),
            "pin_electrical_type": (source.electrical_type,),
            source.pin: (),
            "native_pin_function": (source.function,),
        },
    )


@dataclass(frozen=True, slots=True)
class ComponentShieldPinCandidate(Candidate):
    """A review finding retaining the exact open native shield-pin evidence."""

    source_evidence: UnconnectedComponentShieldPin

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: UnconnectedComponentShieldPin,
        *,
        subject: str,
        message: str,
    ) -> ComponentShieldPinCandidate:
        projection = project_component_shield_pin_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_component_shield_pin_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("Component shield-pin rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("Component shield-pin evidence must match its typed projection")
