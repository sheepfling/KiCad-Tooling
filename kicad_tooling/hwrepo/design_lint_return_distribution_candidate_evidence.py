"""Typed evidence projection for authored connector return-distribution findings."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from .connector_return_distribution_models import (
    ConnectorReturnDistributionCoverageReport,
    ConnectorReturnDistributionEntry,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import NonEmptyText, Reference

_RULE_ID: DesignLintRuleId = "connector.return_distribution"


@dataclass(frozen=True, slots=True)
class ConnectorReturnDistributionFindingEvidence:
    """One non-complete entry retained with its source-bound coverage report."""

    coverage: ConnectorReturnDistributionCoverageReport
    entry: ConnectorReturnDistributionEntry

    def __post_init__(self) -> None:
        if self.coverage.status not in {"COMPLETE", "INCOMPLETE"}:
            raise ValueError("Return-distribution finding evidence requires scanned coverage")
        if self.entry.status not in {"OUT_OF_RANGE", "INCOMPLETE"}:
            raise ValueError("Return-distribution finding evidence requires an open entry")
        if not any(candidate is self.entry for candidate in self.coverage.entries):
            raise ValueError("Return-distribution entry must belong to its source coverage report")


def _pin_assignments(pin_map: Mapping[NonEmptyText, Reference]) -> tuple[str, ...]:
    """Format a typed interface-number to connector-pin assignment map."""
    return tuple(f"interface {number} -> {pin}" for number, pin in sorted(pin_map.items()))


def _ratio_text(value: float) -> str:
    """Keep distinct authored decimal limits visible in review evidence."""
    return str(int(value)) if value.is_integer() else str(value)


def project_return_distribution_evidence(
    source: ConnectorReturnDistributionFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project the exact entry into the stable connector return report fields."""
    entry = source.entry
    ratio = (
        "undefined (no return contacts)"
        if entry.signal_to_return_ratio is None
        else f"{_ratio_text(entry.signal_to_return_ratio)} signals per return"
    )
    evidence = {
        "profile": (entry.id,),
        "connector": (entry.connector_reference or "<no bound connector>",),
        "interface": (entry.interface_id,),
        "signal_contact_count": (str(entry.signal_pin_count),),
        "signal_pins": _pin_assignments(entry.signal_pin_map),
        "return_contact_count": (str(entry.return_pin_count),),
        "return_pins": _pin_assignments(entry.return_pin_map),
        "supply_pins_excluded": _pin_assignments(entry.supply_pin_map),
        "shield_pins_excluded": _pin_assignments(entry.shield_pin_map),
        "other_pins_excluded": _pin_assignments(entry.other_pin_map),
        "unclassified_pins": _pin_assignments(entry.unclassified_pin_map),
        "required_return_contact_count": (str(entry.required_return_pin_count),),
        "signal_to_return_ratio": (ratio,),
        "minimum_signal_pin_count": (str(entry.minimum_signal_pin_count),),
        "maximum_signal_to_return_ratio": (_ratio_text(entry.maximum_signal_to_return_ratio),),
        "basis": (entry.basis,),
        "issues": entry.issues,
    }
    if entry.count_connected_returns_for_ratio:
        evidence["count_connected_returns_for_ratio"] = ("true",)
        evidence["connected_return_pins"] = entry.connected_return_pins
        evidence["return_observed_nets"] = tuple(
            f"{number}={','.join(nets) or 'unconnected'}"
            for number, nets in sorted(entry.return_observed_nets.items())
        )
        evidence["return_open_numbers"] = entry.return_open_numbers
    if (
        entry.minimum_connected_signal_pins is not None
        or entry.minimum_distinct_signal_nets is not None
        or entry.minimum_signal_pins_by_net
    ):
        if entry.minimum_distinct_signal_nets is not None:
            evidence["minimum_distinct_signal_nets"] = (str(entry.minimum_distinct_signal_nets),)
        if entry.minimum_connected_signal_pins is not None:
            evidence["minimum_connected_signal_pins"] = (str(entry.minimum_connected_signal_pins),)
        if entry.minimum_signal_pins_by_net:
            evidence["minimum_signal_pins_by_net"] = tuple(
                f"{net}: {count}" for net, count in sorted(entry.minimum_signal_pins_by_net.items())
            )
        evidence["signal_observed_nets"] = tuple(
            f"{number}={','.join(nets) or 'unconnected'}"
            for number, nets in sorted(entry.signal_observed_nets.items())
        )
        evidence["signal_open_numbers"] = entry.signal_open_numbers
    if entry.required_supply_pin_nets:
        evidence["required_supply_observed_nets"] = tuple(
            f"interface {number}={','.join(nets) or 'unconnected'}"
            for number, nets in sorted(entry.required_supply_observed_nets.items())
        )
        evidence["required_supply_open_pins"] = entry.required_supply_open_pins
        evidence["required_supply_pin_nets"] = tuple(
            f"interface {number}: {net}"
            for number, net in sorted(entry.required_supply_pin_nets.items())
        )
        evidence["supply_pin_net_mismatches"] = entry.supply_pin_net_mismatches
    if entry.required_signal_pin_nets:
        evidence["required_signal_observed_nets"] = tuple(
            f"interface {number}={','.join(nets) or 'unconnected'}"
            for number, nets in sorted(entry.required_signal_observed_nets.items())
        )
        evidence["required_signal_open_pins"] = entry.required_signal_open_pins
        evidence["required_signal_pin_nets"] = tuple(
            f"interface {number}: {net}"
            for number, net in sorted(entry.required_signal_pin_nets.items())
        )
        evidence["signal_pin_net_mismatches"] = entry.signal_pin_net_mismatches
    if entry.minimum_connected_supply_pins is not None:
        evidence["minimum_connected_supply_pins"] = (str(entry.minimum_connected_supply_pins),)
        evidence["supply_observed_nets"] = tuple(
            f"{number}={','.join(nets) or 'unconnected'}"
            for number, nets in sorted(entry.supply_observed_nets.items())
        )
        evidence["supply_open_numbers"] = entry.supply_open_numbers
        evidence["allowed_supply_nets"] = entry.allowed_supply_nets
        evidence["supply_pin_net_mismatches"] = entry.supply_pin_net_mismatches
        if entry.require_common_supply_net:
            evidence["require_common_supply_net"] = ("true",)
    if entry.minimum_supply_pins_by_net:
        evidence["minimum_supply_pins_by_net"] = tuple(
            f"{net}: {count}" for net, count in sorted(entry.minimum_supply_pins_by_net.items())
        )
        evidence["supply_observed_nets"] = tuple(
            f"{number}={','.join(nets) or 'unconnected'}"
            for number, nets in sorted(entry.supply_observed_nets.items())
        )
        evidence["supply_open_numbers"] = entry.supply_open_numbers
    if entry.require_shared_supply_net:
        evidence["require_shared_supply_net"] = ("true",)
        evidence["shared_supply_nets"] = entry.shared_supply_nets
        evidence["supply_peer_connectors"] = entry.supply_peer_connectors
        evidence["missing_supply_connectors"] = entry.missing_supply_connectors
        if entry.shared_supply_group is not None:
            evidence["shared_supply_group"] = (entry.shared_supply_group,)
    if entry.minimum_return_pins_by_net:
        evidence["minimum_return_pins_by_net"] = tuple(
            f"{net}: {count}" for net, count in sorted(entry.minimum_return_pins_by_net.items())
        )
        evidence["return_observed_nets"] = tuple(
            f"{number}={','.join(nets) or 'unconnected'}"
            for number, nets in sorted(entry.return_observed_nets.items())
        )
        evidence["return_open_numbers"] = entry.return_open_numbers
    if entry.required_return_pin_nets:
        evidence["required_return_observed_nets"] = tuple(
            f"interface {number}={','.join(nets) or 'unconnected'}"
            for number, nets in sorted(entry.required_return_observed_nets.items())
        )
        evidence["required_return_open_pins"] = entry.required_return_open_pins
        evidence["required_return_pin_nets"] = tuple(
            f"interface {number}: {net}"
            for number, net in sorted(entry.required_return_pin_nets.items())
        )
        evidence["return_pin_net_mismatches"] = entry.return_pin_net_mismatches
    if entry.minimum_connected_return_pins is not None:
        evidence["minimum_connected_return_pins"] = (str(entry.minimum_connected_return_pins),)
        evidence["connected_return_pins"] = entry.connected_return_pins
    if entry.require_common_return_net:
        evidence["require_common_return_net"] = ("true",)
        evidence["return_net_memberships"] = tuple(
            f"{net}: {', '.join(pins)}"
            for net, pins in sorted(entry.return_net_memberships.items())
        )
    if entry.require_shared_return_net:
        evidence["require_shared_return_net"] = ("true",)
        if entry.include_below_scope_in_shared_return:
            evidence["include_below_scope_in_shared_return"] = ("true",)
        if entry.shared_return_group is not None:
            evidence["shared_return_group"] = (entry.shared_return_group,)
        evidence["shared_return_nets"] = entry.shared_return_nets
        evidence["return_peer_connectors"] = entry.return_peer_connectors
        if entry.expected_shared_connectors or entry.missing_shared_connectors:
            evidence["expected_shared_connectors"] = entry.expected_shared_connectors
            evidence["missing_shared_connectors"] = entry.missing_shared_connectors
    if entry.allowed_return_nets:
        evidence["allowed_return_nets"] = entry.allowed_return_nets
        evidence["matching_return_pins"] = entry.matching_return_pins
    return CandidateEvidenceProjection(rule_id=_RULE_ID, evidence=evidence)


@dataclass(frozen=True, slots=True)
class ConnectorReturnDistributionCandidate(Candidate):
    """Return-distribution finding retaining entry and report source identity."""

    source_evidence: ConnectorReturnDistributionFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorReturnDistributionFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> ConnectorReturnDistributionCandidate:
        projection = project_return_distribution_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_return_distribution_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Return-distribution fields must match their typed source projection")
