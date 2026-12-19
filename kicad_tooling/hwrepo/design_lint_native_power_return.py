"""Project native connector power/return collisions into review candidates."""

from dataclasses import dataclass, field

from .connector_native_power_return import NativePowerReturnSharing, native_power_return_sharing
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_snapshot import snapshot_netlist

RULE_ID = "connector.native_supply_return_share_net"


def project_native_power_return(item: NativePowerReturnSharing) -> CandidateEvidenceProjection:
    return CandidateEvidenceProjection(
        RULE_ID,
        {
            "net": (item.net,),
            "supply_contacts": tuple(f"{pin}: {function}" for pin, function in item.supplies),
            "return_contacts": tuple(f"{pin}: {function}" for pin, function in item.returns),
        },
    )


@dataclass(frozen=True, slots=True)
class NativePowerReturnScan:
    observed: NetlistContract
    declared_references: tuple[str, ...] = ()
    findings: frozenset[NativePowerReturnSharing] = field(init=False)

    def __post_init__(self) -> None:
        observed = snapshot_netlist(self.observed)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(
            self,
            "findings",
            frozenset(native_power_return_sharing(observed, self.declared_references)),
        )


@dataclass(frozen=True, slots=True)
class NativePowerReturnCandidate(Candidate):
    source: NativePowerReturnSharing
    scan: NativePowerReturnScan

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_native_power_return(self.source)
        if (
            self.source not in self.scan.findings
            or self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or self.subject != f"Connector supply and return share {self.source.net}"
        ):
            raise ValueError("Native power return candidate must match its source")


def native_power_return_candidates(
    observed: NetlistContract, declared_references: tuple[str, ...] = ()
) -> tuple[Candidate, ...]:
    scan = NativePowerReturnScan(observed, declared_references)
    return tuple(
        NativePowerReturnCandidate(
            RULE_ID,
            f"Connector supply and return share {item.net}",
            "Named connector supply and return contacts share one native net. Review the "
            "pin functions and approved pinout before deciding whether this is a short.",
            project_native_power_return(item).evidence,
            item,
            scan,
        )
        for item in sorted(scan.findings, key=lambda item: item.net)
    )
