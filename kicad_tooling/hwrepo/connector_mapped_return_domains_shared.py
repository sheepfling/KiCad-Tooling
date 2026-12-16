"""Review distinct mapped return domains sharing a native net."""

from collections import defaultdict
from dataclasses import dataclass

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

RULE_ID = "connector.mapped_return_domains_share_net"


@dataclass(frozen=True, slots=True)
class SharedReturnDomainEvidence:
    observed: NetlistContract
    coverage: ConnectorCoverageReport
    net: str
    contacts: tuple[ConnectorMappedPinEvidence, ...]

    def __post_init__(self) -> None:
        if self.coverage.status != "COMPLETE" or not self.coverage.interface_catalog_sha256:
            raise ValueError("Complete connector catalog evidence is required")
        current = source_matched_connector_pin_evidence(self.observed, self.coverage)
        dnp = {ref.casefold() for ref in self.observed.dnp_components}
        expected = tuple(
            item
            for _, item in sorted(current.items())
            if item.role == "return"
            and item.voltage_domain
            and item.nets == (self.net,)
            and item.unconnected_reason is None
            and item.component_pin.rpartition(".")[0].casefold() not in dnp
        )
        if self.contacts != expected or len({item.voltage_domain for item in expected}) < 2:
            raise ValueError("Distinct return domains must match current fitted source contacts")

    def projection(self) -> CandidateEvidenceProjection:
        return CandidateEvidenceProjection(
            rule_id=RULE_ID,
            evidence={
                "native_shared_net": (self.net,),
                "reviewed_voltage_domains": tuple(
                    sorted({str(c.voltage_domain) for c in self.contacts})
                ),
                "component_pin": tuple(c.component_pin for c in self.contacts),
                "interface_catalog_sha256": (str(self.coverage.interface_catalog_sha256),),
            },
        )


@dataclass(frozen=True, slots=True)
class SharedReturnDomainCandidate(Candidate):
    source: SharedReturnDomainEvidence

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = self.source.projection()
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Return domain candidate must match source evidence")


def shared_return_domain_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[Candidate, ...]:
    if coverage is None or coverage.status != "COMPLETE" or not coverage.interface_catalog_sha256:
        return ()
    dnp = {ref.casefold() for ref in observed.dnp_components}
    groups: dict[str, list[ConnectorMappedPinEvidence]] = defaultdict(list)
    for _, item in sorted(source_matched_connector_pin_evidence(observed, coverage).items()):
        if (
            item.role == "return"
            and item.voltage_domain
            and len(item.nets) == 1
            and item.unconnected_reason is None
            and item.component_pin.rpartition(".")[0].casefold() not in dnp
        ):
            groups[item.nets[0]].append(item)
    candidates: list[Candidate] = []
    for net, contacts in sorted(groups.items()):
        if len({item.voltage_domain for item in contacts}) < 2:
            continue
        source = SharedReturnDomainEvidence(observed, coverage, net, tuple(contacts))
        projection = source.projection()
        candidates.append(
            SharedReturnDomainCandidate(
                RULE_ID,
                f"{net}: distinct mapped return domains share a native net",
                "Source-matched connector return domains share one schematic net. Review the intended bond or isolation. Domain names alone do not establish electrical separation or copper continuity.",
                projection.evidence,
                source,
            )
        )
    return tuple(candidates)
