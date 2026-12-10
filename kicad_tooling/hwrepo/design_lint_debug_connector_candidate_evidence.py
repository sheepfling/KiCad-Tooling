"""Source projection for generic SWD/JTAG connector review prompts."""

from __future__ import annotations

from dataclasses import dataclass

from .debug_connector_models import DebugGenericConnectorPair
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection

DEBUG_CONNECTOR_RULE_ID: DesignLintRuleId = "bus.debug_generic_connector_pair_review"


@dataclass(frozen=True, slots=True)
class DebugConnectorFindingEvidence:
    """One connector and the exact debug endpoint assignments that touch it."""

    pair: DebugGenericConnectorPair


def project_debug_connector_evidence(
    source: DebugConnectorFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project exact connector contacts and native MCU endpoint pin functions."""
    pair = source.pair
    pins_by_net = dict(pair.connector_pins_by_net)
    functions_by_net = dict(pair.connector_functions_by_net)
    role_evidence: dict[str, tuple[str, ...]] = {}
    for endpoint in pair.endpoint_pairs:
        for role, net in (
            (endpoint.first_role, endpoint.first_net),
            (endpoint.second_role, endpoint.second_net),
        ):
            role_evidence[f"{role}_net"] = (net,)
            role_evidence[f"{role}_generic_connector_pins"] = pins_by_net[net]
            role_evidence[f"{role}_generic_pin_functions"] = functions_by_net[net]
    return CandidateEvidenceProjection(
        rule_id=DEBUG_CONNECTOR_RULE_ID,
        evidence={
            "connector": (pair.connector_reference,),
            "connector_native_pin_count": (str(pair.connector_pin_count),),
            "debug_signal_nets": pair.nets,
            "generic_connector_pins_by_net": tuple(
                f"{net}:{','.join(pins)}" for net, pins in pair.connector_pins_by_net
            ),
            "generic_connector_functions_by_net": tuple(
                f"{net}:{','.join(functions)}" for net, functions in pair.connector_functions_by_net
            ),
            "debug_endpoint_pairs": tuple(
                f"{item.reference}:{item.mode}:{item.first_role}={item.first_pin}/{item.first_net};"
                f"{item.second_role}={item.second_pin}/{item.second_net}"
                for item in pair.endpoint_pairs
            ),
            **role_evidence,
            "connector_map_state": ("no current source-matched debug pin map covers this pair",),
        },
    )


@dataclass(frozen=True, slots=True)
class DebugConnectorCandidate(Candidate):
    """Review prompt bound to generic connector contacts on debug nets."""

    source_evidence: DebugConnectorFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: DebugConnectorFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> DebugConnectorCandidate:
        projection = project_debug_connector_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_debug_connector_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Debug connector evidence must match its source projection")
