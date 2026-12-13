"""Typed connector footprint-peer sources and stable finding projections."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, TypeAlias

from .connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinAllOpen,
    ConnectorFootprintPeerPinDivergence,
    ConnectorFootprintPeerPinNamedDivergence,
    ConnectorFootprintPeerPinOpenOutlier,
    ConnectorFootprintPeerPinScan,
)
from .connector_identity import is_return_function, pin_function_is_generic
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .power_rails import explicit_voltage_rail_value

ConnectorFootprintPeerPinCandidateEvidence: TypeAlias = (
    ConnectorFootprintPeerPinDivergence
    | ConnectorFootprintPeerPinOpenOutlier
    | ConnectorFootprintPeerPinAllOpen
)
ConnectorFootprintPeerPinScannedFinding: TypeAlias = (
    ConnectorFootprintPeerPinDivergence
    | ConnectorFootprintPeerPinOpenOutlier
    | ConnectorFootprintPeerPinAllOpen
)


class _HasPeerAssignmentScope(Protocol):
    """Shared named scope carried by footprint-peer scan records."""

    @property
    def peer_assignment_group(self) -> str | None: ...

    @property
    def peer_assignment_basis(self) -> tuple[str, ...]: ...


_SCAN_BOUND_RULE_IDS = frozenset(
    {
        "connector.footprint_peer_pin_assignment_divergence",
        "connector.footprint_peer_pin_open_outlier",
        "connector.footprint_peer_pin_unanchored_open_outlier",
        "connector.footprint_peer_pin_all_open_unanchored",
    }
)


def project_connector_footprint_peer_pin_evidence(
    source: ConnectorFootprintPeerPinCandidateEvidence,
) -> CandidateEvidenceProjection:
    """Project a typed footprint-peer scan record to its established report fields."""
    _require_peer_scope(source)
    evidence: dict[str, tuple[str, ...]] = {
        "value": (source.value,),
        "footprint": (source.footprint,),
        "pin_number": (source.pin_number,),
        "pin_function": (source.pin_function,),
        "assignments": _formatted_assignments(source),
    }

    if isinstance(source, ConnectorFootprintPeerPinDivergence):
        if not source.common_anchor_pin_numbers or any(
            not nets for nets in source.assignments.values()
        ):
            raise ValueError("Footprint-peer divergence requires assigned peers and an anchor")
        if len(set(source.assignments.values())) < 2:
            raise ValueError("Footprint-peer divergence requires different assignments")
        evidence.update(
            {
                "symbols": source.symbols,
                "common_anchor_pin_numbers": source.common_anchor_pin_numbers,
            }
        )
        rule_id = "connector.footprint_peer_pin_assignment_divergence"
    elif isinstance(source, ConnectorFootprintPeerPinOpenOutlier):
        if not pin_function_is_generic(source.pin_function):
            raise ValueError("Generic footprint-peer open evidence requires a generic pin function")
        expected_open_pins = tuple(pin for pin, nets in source.assignments.items() if not nets)
        if not expected_open_pins or source.open_pins != expected_open_pins:
            raise ValueError("Footprint-peer open evidence must match its open assignments")
        if source.common_anchor_pin_numbers:
            if not any(source.assignments.values()):
                raise ValueError("Anchored footprint-peer open evidence requires assigned peers")
            rule_id = "connector.footprint_peer_pin_open_outlier"
        else:
            assigned_nets = tuple(net for nets in source.assignments.values() for net in nets)
            if (
                len(source.assignments) < 2
                or not assigned_nets
                or any(len(nets) > 1 for nets in source.assignments.values())
                or len(set(assigned_nets)) != 1
            ):
                raise ValueError(
                    "Unanchored footprint-peer open evidence requires one exact assigned net"
                )
            rule_id = "connector.footprint_peer_pin_unanchored_open_outlier"
        evidence.update(
            {
                "open_pins": source.open_pins,
                "symbols": source.symbols,
                "common_anchor_pin_numbers": source.common_anchor_pin_numbers,
            }
        )
    else:
        if not pin_function_is_generic(source.pin_function):
            raise ValueError("Generic footprint-peer all-open evidence requires a generic pin")
        if len(source.assignments) < 2 or any(source.assignments.values()):
            raise ValueError("Footprint-peer all-open evidence requires at least two open peers")
        if source.common_anchor_pin_numbers:
            rule_id = "connector.footprint_peer_pin_all_open"
        else:
            rule_id = "connector.footprint_peer_pin_all_open_unanchored"
        evidence.update(
            {
                "open_pins": tuple(source.assignments),
                "symbols": source.symbols,
                "common_anchor_pin_numbers": source.common_anchor_pin_numbers,
            }
        )

    evidence.update(_peer_assignment_scope(source))
    return CandidateEvidenceProjection(rule_id=rule_id, evidence=evidence)


@dataclass(frozen=True, slots=True)
class ConnectorFootprintPeerPinCandidate(Candidate):
    """Internal finding that retains its immutable footprint-peer scan record."""

    source_evidence: ConnectorFootprintPeerPinCandidateEvidence
    scan_evidence: ConnectorFootprintPeerPinScanEvidence | None = None

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorFootprintPeerPinCandidateEvidence,
        *,
        subject: str,
        message: str,
    ) -> ConnectorFootprintPeerPinCandidate:
        projection = project_connector_footprint_peer_pin_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    @classmethod
    def from_scan(
        cls,
        scan: ConnectorFootprintPeerPinScan,
        finding: ConnectorFootprintPeerPinScannedFinding,
        *,
        subject: str,
        message: str,
    ) -> ConnectorFootprintPeerPinCandidate:
        """Build a scan-bound connector candidate from its exact peer scan."""
        scan_evidence = ConnectorFootprintPeerPinScanEvidence(scan, finding)
        projection = project_connector_footprint_peer_pin_scan_evidence(scan_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=finding,
            scan_evidence=scan_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_footprint_peer_pin_evidence(self.source_evidence)
        if projection.rule_id in _SCAN_BOUND_RULE_IDS:
            if self.scan_evidence is None or self.scan_evidence.finding is not self.source_evidence:
                raise ValueError("Footprint-peer finding requires its exact source scan")
            projection = project_connector_footprint_peer_pin_scan_evidence(self.scan_evidence)
        elif self.scan_evidence is not None:
            raise ValueError("Only footprint-peer divergence candidates retain this scan evidence")
        if self.rule_id != projection.rule_id:
            raise ValueError("Connector footprint-peer rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("Connector footprint-peer evidence must match its typed projection")


@dataclass(frozen=True, slots=True)
class ConnectorFootprintPeerPinScanEvidence:
    """One generic peer finding bound to its exact source scan."""

    scan: ConnectorFootprintPeerPinScan
    finding: ConnectorFootprintPeerPinScannedFinding

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Check source freshness and exact finding membership in the scan."""
        self.scan.source.validate_current_source()
        if isinstance(self.finding, ConnectorFootprintPeerPinDivergence):
            findings = self.scan.divergences
        elif isinstance(self.finding, ConnectorFootprintPeerPinAllOpen):
            findings = (
                self.scan.all_open
                if self.finding.common_anchor_pin_numbers
                else self.scan.unanchored_all_open
            )
        elif self.finding.common_anchor_pin_numbers:
            findings = self.scan.open_outliers
        else:
            findings = self.scan.unanchored_open_outliers
        if not any(self.finding is current for current in findings):
            raise ValueError("Footprint-peer finding must belong to its exact source scan")


def project_connector_footprint_peer_pin_scan_evidence(
    source: ConnectorFootprintPeerPinScanEvidence,
) -> CandidateEvidenceProjection:
    """Project a generic peer finding only while its exact source scan is current."""
    source.validate_current_source()
    projection = project_connector_footprint_peer_pin_evidence(source.finding)
    if projection.rule_id not in _SCAN_BOUND_RULE_IDS:
        raise ValueError("Footprint-peer source scan requires a supported generic finding")
    return projection


def _formatted_assignments(
    source: ConnectorFootprintPeerPinCandidateEvidence,
) -> tuple[str, ...]:
    return tuple(
        f"{pin}={','.join(nets) if nets else '<unassigned>'}"
        for pin, nets in source.assignments.items()
    )


def _peer_assignment_scope(
    source: _HasPeerAssignmentScope,
) -> dict[str, tuple[str, ...]]:
    if (source.peer_assignment_group is None) != (not source.peer_assignment_basis):
        raise ValueError("Scoped footprint-peer findings require their reviewed basis")
    if source.peer_assignment_group is None:
        return {}
    return {
        "peer_assignment_group": (source.peer_assignment_group,),
        "peer_assignment_basis": source.peer_assignment_basis,
    }


def _require_peer_scope(source: ConnectorFootprintPeerPinCandidateEvidence) -> None:
    if not source.assignments or not source.symbols:
        raise ValueError("Footprint-peer evidence requires assignments and peer symbols")


@dataclass(frozen=True, slots=True)
class ConnectorFootprintSameVoltagePowerInputAssignment:
    """One peer pin's source net and explicitly labeled nominal voltage."""

    pin: str
    net: str
    nominal_voltage_v: Decimal

    def __post_init__(self) -> None:
        if not self.pin.strip() or not self.net.strip():
            raise ValueError("Same-voltage peer assignments require pin and net identities")
        if explicit_voltage_rail_value(self.net) != self.nominal_voltage_v:
            raise ValueError("Same-voltage peer assignment must match its explicit rail label")


@dataclass(frozen=True, slots=True)
class ConnectorFootprintSameVoltagePowerInputEvidence:
    """A same-voltage connector-peer clue bound to its exact native scan."""

    scan: ConnectorFootprintPeerPinScan
    finding: ConnectorFootprintPeerPinNamedDivergence
    assignments: tuple[ConnectorFootprintSameVoltagePowerInputAssignment, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "assignments", tuple(self.assignments))
        self.validate_current_source()

    @property
    def nominal_voltage_v(self) -> Decimal:
        """Return the common label value after source validation."""
        self.validate_current_source()
        return self.assignments[0].nominal_voltage_v

    def validate_current_source(self) -> None:
        """Reject a stale scan, detached finding, or altered peer assignment."""
        self.scan.source.validate_current_source()
        if self.finding.source is not self.scan.source or not any(
            current is self.finding for current in self.scan.named_divergences
        ):
            raise ValueError("Same-voltage finding must belong to its exact footprint-peer scan")
        if (
            self.finding.pin_electrical_type.strip().casefold() != "power_in"
            or is_return_function(self.finding.pin_function)
            or self.finding.common_anchor_pin_numbers
        ):
            raise ValueError("Same-voltage evidence requires an unanchored native power input")
        if len(self.finding.assignments) < 2 or any(
            len(nets) != 1 for nets in self.finding.assignments.values()
        ):
            raise ValueError("Same-voltage evidence requires one assignment for every peer")

        expected: list[ConnectorFootprintSameVoltagePowerInputAssignment] = []
        for pin, nets in self.finding.assignments.items():
            net = nets[0]
            voltage = explicit_voltage_rail_value(net)
            if voltage is None or voltage <= 0:
                raise ValueError("Same-voltage evidence requires a supported positive rail label")
            expected.append(
                ConnectorFootprintSameVoltagePowerInputAssignment(
                    pin=pin,
                    net=net,
                    nominal_voltage_v=voltage,
                )
            )
        expected_assignments = tuple(expected)
        voltages = {item.nominal_voltage_v for item in expected_assignments}
        nets = {item.net for item in expected_assignments}
        if len(voltages) != 1 or len(nets) < 2:
            raise ValueError(
                "Same-voltage evidence requires distinct nets with one nominal voltage"
            )
        if self.assignments != expected_assignments:
            raise ValueError("Same-voltage assignment records must match their native scan source")


def project_connector_footprint_same_voltage_power_input_evidence(
    source: ConnectorFootprintSameVoltagePowerInputEvidence,
) -> CandidateEvidenceProjection:
    """Project the typed same-voltage peer source into its existing report fields."""
    source.validate_current_source()
    finding = source.finding
    evidence: dict[str, tuple[str, ...]] = {
        "value": (finding.value,),
        "footprint": (finding.footprint,),
        "pin_number": (finding.pin_number,),
        "pin_function": (finding.pin_function,),
        "pin_electrical_type": (finding.pin_electrical_type.strip().casefold(),),
        "nominal_voltage_v": (str(source.nominal_voltage_v),),
        "assignments": tuple(f"{item.pin}={item.net}" for item in source.assignments),
        "symbols": finding.symbols,
    }
    evidence.update(_peer_assignment_scope(finding))
    return CandidateEvidenceProjection(
        rule_id="connector.footprint_same_voltage_power_input_unanchored",
        evidence=evidence,
    )


@dataclass(frozen=True, slots=True)
class ConnectorFootprintSameVoltagePowerInputCandidate(Candidate):
    """Candidate retaining its typed same-voltage peer source and scan."""

    source_evidence: ConnectorFootprintSameVoltagePowerInputEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorFootprintSameVoltagePowerInputEvidence,
        *,
        subject: str,
        message: str,
    ) -> ConnectorFootprintSameVoltagePowerInputCandidate:
        projection = project_connector_footprint_same_voltage_power_input_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_footprint_same_voltage_power_input_evidence(
            self.source_evidence
        )
        finding = self.source_evidence.finding
        expected_subject = (
            f"{finding.value} [{finding.footprint}] pin {finding.pin_number} "
            f"({finding.pin_function})"
        )
        if (
            self.rule_id != projection.rule_id
            or self.subject != expected_subject
            or self.evidence != projection.evidence
        ):
            raise ValueError(
                "Same-voltage candidate fields must match their typed source projection"
            )
