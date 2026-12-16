"""Source-bound evidence for mapped supply and return contacts sharing a net."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .named_rail_roles import named_rail_role_clue
from .netlist_contract_models import NetlistContract
from .resistor_paths import positive_power_nets

RULE_ID = "connector.mapped_supply_return_share_net"


def unclassified_power_return_net(observed: NetlistContract, net: str) -> bool:
    """Leave recognized rail labels to the existing role checks."""
    return net not in positive_power_nets(observed) and named_rail_role_clue(net) != "return-like"


@dataclass(frozen=True, slots=True)
class MappedPowerReturnEvidence:
    observed: NetlistContract
    coverage: ConnectorCoverageReport
    net: str
    supplies: tuple[ConnectorMappedPinEvidence, ...]
    returns: tuple[ConnectorMappedPinEvidence, ...]

    def __post_init__(self) -> None:
        if self.coverage.status != "COMPLETE" or not self.coverage.interface_catalog_sha256:
            raise ValueError("Complete catalog evidence is required")
        current = source_matched_connector_pin_evidence(self.observed, self.coverage)
        if not unclassified_power_return_net(self.observed, self.net):
            raise ValueError("Recognized rails belong to existing role checks")
        dnp = {ref.casefold() for ref in self.observed.dnp_components}
        for role, contacts in (("supply", self.supplies), ("return", self.returns)):
            expected = tuple(
                contact
                for _, contact in sorted(current.items())
                if contact.role == role
                and contact.nets == (self.net,)
                and contact.unconnected_reason is None
                and contact.component_pin.rpartition(".")[0].casefold() not in dnp
            )
            if not expected or contacts != expected:
                raise ValueError("Mapped power contacts must match all fitted native sources")


def project_mapped_power_return(source: MappedPowerReturnEvidence) -> CandidateEvidenceProjection:
    """Project the exact mapped contacts and catalog identity."""
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "assigned_net": (source.net,),
            "supply_component_pin": tuple(c.component_pin for c in source.supplies),
            "return_component_pin": tuple(c.component_pin for c in source.returns),
            "supply_interface_signal": tuple(sorted({c.interface_signal for c in source.supplies})),
            "return_interface_signal": tuple(sorted({c.interface_signal for c in source.returns})),
            "interface_catalog_sha256": (str(source.coverage.interface_catalog_sha256),),
        },
    )


@dataclass(frozen=True, slots=True)
class MappedPowerReturnCandidate(Candidate):
    source_evidence: MappedPowerReturnEvidence

    @classmethod
    def from_source(cls, source: MappedPowerReturnEvidence) -> MappedPowerReturnCandidate:
        projection = project_mapped_power_return(source)
        return cls(
            rule_id=projection.rule_id,
            subject=f"Mapped supply and return contacts share native net {source.net}",
            message=(
                f"Source-matched connector supply and return contacts share {source.net}. "
                "Review the pin map and intended connection. Roles alone do not establish "
                "electrical potential or PCB copper continuity."
            ),
            evidence=projection.evidence,
            source_evidence=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_mapped_power_return(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Mapped power fields must match source evidence")
