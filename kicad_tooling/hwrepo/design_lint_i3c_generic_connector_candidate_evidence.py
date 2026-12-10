"""Typed candidate projection for generic I3C connector reviews."""

from __future__ import annotations

from dataclasses import dataclass

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .i3c_generic_connector_models import I3cGenericConnectorPair

I3C_GENERIC_CONNECTOR_RULE_ID: DesignLintRuleId = "bus.i3c_generic_connector_pair_review"


def project_i3c_generic_connector_evidence(
    pair: I3cGenericConnectorPair,
) -> CandidateEvidenceProjection:
    """Project native I3C endpoint and connector evidence into stable report fields."""
    endpoint_pairs = tuple(
        (
            f"{item.reference}:channel={item.channel or 'unindexed'};"
            f"{item.sda_pin}={item.sda_function}/{item.sda_net};"
            f"{item.scl_pin}={item.scl_function}/{item.scl_net}"
        )
        for item in pair.endpoint_pairs
    )
    evidence = {
        "connector_pin_count": (str(pair.connector_pin_count),),
        "I3C_SDA_generic_connector_pins": pair.sda_connector_pins,
        "I3C_SDA_generic_connector_functions": pair.sda_connector_functions,
        "I3C_SDA_net": (pair.sda_net,),
        "I3C_SCL_generic_connector_pins": pair.scl_connector_pins,
        "I3C_SCL_generic_connector_functions": pair.scl_connector_functions,
        "I3C_SCL_net": (pair.scl_net,),
        "I3C_endpoint_pairs": endpoint_pairs,
    }
    return CandidateEvidenceProjection(rule_id=I3C_GENERIC_CONNECTOR_RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class I3cGenericConnectorCandidate(Candidate):
    """Review candidate retaining its native I3C and connector pin evidence."""

    source_evidence: I3cGenericConnectorPair

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: I3cGenericConnectorPair,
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
            raise ValueError(
                "I3C connector candidate must match its typed native source projection"
            )
