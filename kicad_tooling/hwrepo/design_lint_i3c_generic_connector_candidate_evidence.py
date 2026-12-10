"""Source projection for generic connector I3C pair review prompts."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .i3c_generic_connector_models import I3cGenericConnectorPair

I3C_GENERIC_CONNECTOR_RULE_ID: DesignLintRuleId = "bus.i3c_generic_connector_pair_review"


@dataclass(frozen=True, slots=True)
class I3cGenericConnectorFindingEvidence:
    """One generic connector assignment and its recognized I3C endpoints."""

    pair: I3cGenericConnectorPair


def project_i3c_generic_connector_evidence(
    source: I3cGenericConnectorFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project connector pins, exact I3C nets, channels, and endpoint pins."""
    pair = source.pair
    return CandidateEvidenceProjection(
        rule_id=I3C_GENERIC_CONNECTOR_RULE_ID,
        evidence={
            "connector": (pair.connector_reference,),
            "connector_native_pin_count": (str(pair.connector_pin_count),),
            "I3C_SDA_net": (pair.sda_net,),
            "I3C_SDA_generic_connector_pins": pair.sda_connector_pins,
            "I3C_SDA_generic_pin_functions": pair.sda_connector_functions,
            "I3C_SCL_net": (pair.scl_net,),
            "I3C_SCL_generic_connector_pins": pair.scl_connector_pins,
            "I3C_SCL_generic_pin_functions": pair.scl_connector_functions,
            "I3C_endpoint_pairs": tuple(
                f"{item.reference}:channel={item.channel or 'unindexed'}:"
                f"{item.sda_pin}=I3C_SDA/{item.sda_net};"
                f"{item.scl_pin}=I3C_SCL/{item.scl_net}"
                for item in pair.endpoint_pairs
            ),
            "connector_map_state": (
                "no source-matched I3C SDA/SCL connector pin map covers this pair",
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class I3cGenericConnectorCandidate(Candidate):
    """Review prompt bound to one generic connector/I3C assignment."""

    source_evidence: I3cGenericConnectorFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: I3cGenericConnectorFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> I3cGenericConnectorCandidate:
        projection = project_i3c_generic_connector_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_i3c_generic_connector_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("I3C generic-connector evidence must match its source projection")
