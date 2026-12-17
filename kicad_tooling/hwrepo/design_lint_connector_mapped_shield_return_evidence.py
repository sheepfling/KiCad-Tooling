"""Source-bound evidence for mapped shield and return contacts sharing a net."""

from dataclasses import dataclass

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .named_rail_roles import named_rail_role_clue
from .netlist_contract_models import NetlistContract
from .resistor_paths import positive_power_nets

RULE_ID = "connector.mapped_shield_return_share_net"


@dataclass(frozen=True, slots=True)
class MappedShieldReturnEvidence:
    observed: NetlistContract
    coverage: ConnectorCoverageReport
    net: str
    shields: tuple[ConnectorMappedPinEvidence, ...]
    returns: tuple[ConnectorMappedPinEvidence, ...]

    def __post_init__(self) -> None:
        if self.coverage.status != "COMPLETE" or not self.coverage.interface_catalog_sha256:
            raise ValueError("Complete catalog evidence is required")
        if named_rail_role_clue(self.net) is not None or self.net in positive_power_nets(
            self.observed
        ):
            raise ValueError("Recognized rails belong to existing role checks")
        current = source_matched_connector_pin_evidence(self.observed, self.coverage)
        dnp = {ref.casefold() for ref in self.observed.dnp_components}
        for role, contacts in (("shield", self.shields), ("return", self.returns)):
            expected = tuple(
                contact
                for _, contact in sorted(current.items())
                if contact.role == role
                and contact.nets == (self.net,)
                and contact.unconnected_reason is None
                and contact.component_pin.rpartition(".")[0].casefold() not in dnp
            )
            if not expected or contacts != expected:
                raise ValueError("Mapped shield and return contacts must match all fitted sources")


def project_mapped_shield_return(source: MappedShieldReturnEvidence) -> CandidateEvidenceProjection:
    """Project the exact mapped contacts and catalog identity."""
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "assigned_net": (source.net,),
            "shield_component_pin": tuple(c.component_pin for c in source.shields),
            "return_component_pin": tuple(c.component_pin for c in source.returns),
            "shield_interface_signal": tuple(sorted({c.interface_signal for c in source.shields})),
            "return_interface_signal": tuple(sorted({c.interface_signal for c in source.returns})),
            "interface_catalog_sha256": (str(source.coverage.interface_catalog_sha256),),
        },
    )


@dataclass(frozen=True, slots=True)
class MappedShieldReturnCandidate(Candidate):
    source_evidence: MappedShieldReturnEvidence

    @classmethod
    def from_source(cls, source: MappedShieldReturnEvidence) -> "MappedShieldReturnCandidate":
        projection = project_mapped_shield_return(source)
        return cls(
            rule_id=projection.rule_id,
            subject=f"Mapped shield and return contacts share native net {source.net}",
            message=(
                f"Source-matched shield and return contacts share {source.net}. "
                "Review the intended bonding strategy. A direct bond may be intentional. "
                "The net assignment does not establish chassis bonding or PCB continuity."
            ),
            evidence=projection.evidence,
            source_evidence=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_mapped_shield_return(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Mapped shield-return fields must match source evidence")
