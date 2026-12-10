"""Source-bound evidence for unanchored same-voltage connector power inputs."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinNamedDivergence
from .connector_identity import is_return_function
from .design_lint_connector_footprint_named_divergence_evidence import (
    validate_current_connector_footprint_named_divergence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .power_rails import explicit_voltage_rail_value

RULE_ID: DesignLintRuleId = "connector.footprint_same_voltage_power_input_unanchored"


def same_voltage_power_input_nominal_voltage(
    divergence: ConnectorFootprintPeerPinNamedDivergence,
) -> Decimal | None:
    """Return the shared explicit voltage when a named source row qualifies."""
    if (
        divergence.pin_electrical_type.strip().casefold() != "power_in"
        or is_return_function(divergence.pin_function)
        or divergence.common_anchor_pin_numbers
        or len(divergence.assignments) < 2
        or any(len(nets) != 1 for nets in divergence.assignments.values())
    ):
        return None

    assignment_values = tuple(
        (nets[0], explicit_voltage_rail_value(nets[0])) for nets in divergence.assignments.values()
    )
    voltages = {voltage for _, voltage in assignment_values}
    net_names = {net for net, _ in assignment_values}
    if None in voltages or len(voltages) != 1 or len(net_names) < 2:
        return None
    return next(iter(voltages))


@dataclass(frozen=True, slots=True)
class ConnectorSameVoltagePowerInputEvidence:
    """One unanchored named divergence, its native scan source, and voltage."""

    divergence: ConnectorFootprintPeerPinNamedDivergence
    nominal_voltage_v: Decimal

    def __post_init__(self) -> None:
        current_voltage = same_voltage_power_input_nominal_voltage(self.divergence)
        if current_voltage is None or current_voltage != self.nominal_voltage_v:
            raise ValueError("Same-voltage connector evidence must match the current source rails")
        validate_current_connector_footprint_named_divergence(
            self.divergence.source,
            self.divergence,
            require_common_anchor=False,
        )


def project_connector_same_voltage_power_input_evidence(
    source: ConnectorSameVoltagePowerInputEvidence,
) -> CandidateEvidenceProjection:
    """Project the established report fields, including the optional peer scope."""
    divergence = source.divergence
    evidence: dict[str, tuple[str, ...]] = {
        "value": (divergence.value,),
        "footprint": (divergence.footprint,),
        "pin_number": (divergence.pin_number,),
        "pin_function": (divergence.pin_function,),
        "pin_electrical_type": (divergence.pin_electrical_type.strip().casefold(),),
        "nominal_voltage_v": (str(source.nominal_voltage_v),),
        "assignments": tuple(f"{pin}={nets[0]}" for pin, nets in divergence.assignments.items()),
        "symbols": divergence.symbols,
    }
    if divergence.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (divergence.peer_assignment_group,)
        evidence["peer_assignment_basis"] = divergence.peer_assignment_basis
    return CandidateEvidenceProjection(rule_id=RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class ConnectorSameVoltagePowerInputCandidate(Candidate):
    """Candidate whose report evidence is checked against its typed peer scan."""

    source_evidence: ConnectorSameVoltagePowerInputEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorSameVoltagePowerInputEvidence,
        *,
        subject: str,
        message: str,
    ) -> ConnectorSameVoltagePowerInputCandidate:
        projection = project_connector_same_voltage_power_input_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_same_voltage_power_input_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError(
                "Same-voltage connector fields must match their typed source projection"
            )
