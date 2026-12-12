"""Typed evidence projection for shared SPI and serial peer-voltage findings."""

from __future__ import annotations

from dataclasses import dataclass, field

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .digital_peer_voltage_scan import (
    format_nominal_voltage,
    scan_digital_peer_voltage_reviews,
)
from .digital_peer_voltage_types import (
    DigitalPeerVoltageLintContext,
    DigitalPeerVoltageReview,
    DigitalPeerVoltageScan,
)
from .netlist_contract_models import NetlistContract

_SPI_PEER_VOLTAGE: DesignLintRuleId = "bus.spi_peer_voltage_review"
_SERIAL_PEER_VOLTAGE: DesignLintRuleId = "bus.serial_peer_voltage_review"


@dataclass(frozen=True, slots=True)
class DigitalPeerVoltageScanEvidence:
    """A deterministic peer-voltage scan captured against its exact current inputs."""

    observed: NetlistContract
    scope: DigitalPeerVoltageLintContext
    scan: DigitalPeerVoltageScan
    source_netlist: str = field(repr=False, compare=False)
    source_scope: tuple[str, ...] = field(repr=False, compare=False)
    source_reviews: tuple[DigitalPeerVoltageReview, ...] = field(repr=False, compare=False)

    def __init__(
        self,
        observed: NetlistContract,
        scope: DigitalPeerVoltageLintContext,
        scan: DigitalPeerVoltageScan,
    ) -> None:
        source_netlist = observed.model_dump_json()
        source_scope = _digital_peer_scope_snapshot(scope)
        expected_scan = scan_digital_peer_voltage_reviews(observed, scope.analysis)
        if expected_scan != scan:
            raise ValueError("Digital peer-voltage scan does not match its exact source inputs")
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "scope", scope)
        object.__setattr__(self, "scan", scan)
        object.__setattr__(self, "source_netlist", source_netlist)
        object.__setattr__(self, "source_scope", source_scope)
        object.__setattr__(self, "source_reviews", scan.reviews)
        self.validate_source()

    def validate_source(self) -> None:
        """Reject source, scope, or derived-review changes after capture."""
        if self.observed.model_dump_json() != self.source_netlist:
            raise ValueError("Digital peer-voltage scan is stale against the source netlist")
        if _digital_peer_scope_snapshot(self.scope) != self.source_scope:
            raise ValueError("Digital peer-voltage scan is stale against its authored scope")
        if self.scan.reviews != self.source_reviews:
            raise ValueError("Digital peer-voltage reviews changed after source capture")


def _digital_peer_scope_snapshot(scope: DigitalPeerVoltageLintContext) -> tuple[str, ...]:
    analysis = None if scope.analysis is None else scope.analysis.model_dump_json()
    return (scope.state, scope.source_path or "", scope.source_sha256 or "", analysis or "")


def capture_digital_peer_voltage_scan(
    observed: NetlistContract,
    scope: DigitalPeerVoltageLintContext,
    scan: DigitalPeerVoltageScan,
) -> DigitalPeerVoltageScanEvidence:
    """Bind one calculated scan to the exact netlist and authored map it was checked against."""
    return DigitalPeerVoltageScanEvidence(observed, scope, scan)


@dataclass(frozen=True, slots=True)
class DigitalPeerVoltageFindingEvidence:
    """One peer review retained with its exact native scan and authored-map scope."""

    scan_evidence: DigitalPeerVoltageScanEvidence
    peer: DigitalPeerVoltageReview

    def __post_init__(self) -> None:
        self.validate_source()

    def validate_source(self) -> None:
        """Require the peer to remain a result of the unchanged captured scan."""
        self.scan_evidence.validate_source()
        if self.peer not in self.scan_evidence.scan.reviews:
            raise ValueError("Digital peer-voltage finding must belong to its exact source scan")


def project_digital_peer_voltage_evidence(
    source: DigitalPeerVoltageFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project one protocol-specific peer review into stable report fields."""
    source.validate_source()
    peer = source.peer
    assignment_key = (
        "shared_SPI_pin_assignments" if peer.interface == "SPI" else "shared_serial_pin_assignments"
    )
    rule_id = _SPI_PEER_VOLTAGE if peer.interface == "SPI" else _SERIAL_PEER_VOLTAGE
    evidence = {
        "output_component": (peer.output_reference,),
        "input_component": (peer.input_reference,),
        "output_supply_net": (peer.output_rail.net,),
        "output_supply_label_value": (format_nominal_voltage(peer.output_rail.voltage_v),),
        "input_supply_net": (peer.input_rail.net,),
        "input_supply_label_value": (format_nominal_voltage(peer.input_rail.voltage_v),),
        assignment_key: tuple(
            f"{link.net}: {link.output_pin} ({link.output_function}, {link.output_type}) -> "
            f"{link.input_pin} ({link.input_function}, {link.input_type})"
            for link in peer.links
        ),
        "authored_voltage_map_state": (source.scan_evidence.scope.state,),
    }
    if source.scan_evidence.scope.source_path is not None:
        evidence["electrical_contract_path"] = (source.scan_evidence.scope.source_path,)
    if source.scan_evidence.scope.source_sha256 is not None:
        evidence["electrical_contract_sha256"] = (source.scan_evidence.scope.source_sha256,)
    return CandidateEvidenceProjection(rule_id=rule_id, evidence=evidence)


@dataclass(frozen=True, slots=True)
class DigitalPeerVoltageCandidate(Candidate):
    """Peer-voltage candidate retaining its typed native and authored sources."""

    source_evidence: DigitalPeerVoltageFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: DigitalPeerVoltageFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> DigitalPeerVoltageCandidate:
        projection = project_digital_peer_voltage_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_digital_peer_voltage_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Digital peer-voltage fields must match their typed source projection")
