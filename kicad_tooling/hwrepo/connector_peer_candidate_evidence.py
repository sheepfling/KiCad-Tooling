"""Review messages and source evidence for repeated connector-pin findings."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TypeAlias

from .connector_comparison_scope_types import (
    ConnectorComparisonScopes,
    connector_comparison_scopes_by_reference,
)
from .connector_coverage_models import ConnectorMappedPinEvidenceByComponentPin
from .connector_identity import (
    connector_power_function_key,
    power_function_key,
    similar_connector_pin_groups,
)
from .connector_peer_pin_findings import (
    connector_peer_pin_assignment_divergences,
    connector_peer_pin_assignment_outliers,
)
from .connector_peer_pin_models import SimilarConnectorPinGroup
from .connector_peer_pin_scan import (
    ConnectorPeerPinAssignmentDivergence,
    ConnectorPeerPinAssignmentOutlier,
)
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract


def connector_group_message(group: SimilarConnectorPinGroup) -> str:
    """Describe why a repeated-pin group needs review without declaring intent."""
    if group.return_comparison_group is not None:
        scope = (
            " This comparison is scoped to source-reviewed return-comparison group "
            f"{group.return_comparison_group}; grouping scopes comparisons only and does not "
            "establish continuity, bonding, or electrical isolation."
        )
    elif group.supply_comparison_group is not None:
        scope = (
            " This comparison is scoped to source-reviewed supply-comparison group "
            f"{group.supply_comparison_group}; grouping scopes comparisons only and does not "
            "require common power nets or assert that other domains are isolated."
        )
    elif group.peer_assignment_group is not None:
        scope = (
            " This comparison is scoped to source-reviewed peer-assignment group "
            f"{group.peer_assignment_group}."
        )
    else:
        scope = ""
    if group.reviewed_role == "supply" and group.reviewed_voltage_domain is not None:
        return (
            "Connector supply contacts with the same source-reviewed voltage domain "
            f"({group.reviewed_voltage_domain}) use different or missing nets. Review whether "
            "they share a rail, are intentionally switched or isolated, or have independent "
            "sources; this role and domain classification does not require commonality." + scope
        )
    if group.function == "ground/return":
        return (
            "Connector return pins identified by symbol functions or the source-matched project "
            "interface map use different or missing nets. Review whether the domains should be "
            "common, bonded, or intentionally isolated; role classification alone does not "
            "require commonality." + scope
        )
    if connector_power_function_key(group.function) is not None:
        return (
            "Matching connector supply pins use different or missing nets. Review whether they "
            "share a rail, are intentionally separate, or have independent supplies." + scope
        )
    return (
        "Matching connector pin functions use different or missing nets. Review the intended "
        "pinout and signal relationship." + scope
    )


def connector_group_evidence(
    group: SimilarConnectorPinGroup,
    observed: NetlistContract,
    reviewed_connector_pins: ConnectorMappedPinEvidenceByComponentPin,
) -> dict[str, tuple[str, ...]]:
    """Add authored comparison-scope and mapped-role evidence to a lint finding."""
    evidence: dict[str, tuple[str, ...]] = {}
    if group.peer_assignment_group is not None:
        evidence.update(
            {
                "peer_assignment_group": (group.peer_assignment_group,),
                "peer_assignment_basis": group.peer_assignment_basis,
            }
        )
    if group.return_comparison_group is not None:
        evidence.update(
            {
                "return_comparison_group": (group.return_comparison_group,),
                "return_comparison_basis": group.return_comparison_basis,
            }
        )
    if group.supply_comparison_group is not None:
        evidence.update(
            {
                "supply_comparison_group": (group.supply_comparison_group,),
                "supply_comparison_basis": group.supply_comparison_basis,
            }
        )
    evidence.update(_connector_group_role_source_evidence(group, observed, reviewed_connector_pins))
    return evidence


def _connector_group_role_source_evidence(
    group: SimilarConnectorPinGroup,
    observed: NetlistContract,
    reviewed_connector_pins: ConnectorMappedPinEvidenceByComponentPin,
) -> dict[str, tuple[str, ...]]:
    if group.reviewed_role == "supply" and group.reviewed_voltage_domain is not None:
        domain = str(group.reviewed_voltage_domain)
        sources = [
            f"{pin}: project interface catalog role=supply; "
            f"voltage_domain={domain}; "
            f"native symbol function={observed.pin_functions.get(pin) or '<unnamed>'}"
            for pin in sorted(group.pins)
        ]
        evidence = {
            "role_classification_sources": tuple(sources),
            "reviewed_voltage_domain": (domain,),
        }
        evidence.update(_normalized_supply_category_source_evidence(group, observed))
        return evidence
    if group.function != "ground/return":
        return _normalized_supply_category_source_evidence(group, observed)

    sources: list[str] = []
    has_catalog_role = False
    for pin in sorted(group.pins):
        native_function = observed.pin_functions.get(pin) or "<unnamed>"
        mapped = reviewed_connector_pins.get(pin)
        if mapped is not None and mapped.role == "return":
            has_catalog_role = True
            sources.append(
                f"{pin}: project interface catalog role=return; "
                f"native symbol function={native_function}"
            )
        else:
            sources.append(f"{pin}: native symbol function={native_function}")
    if not has_catalog_role:
        return {}
    return {"role_classification_sources": tuple(sources)}


def _normalized_supply_category_source_evidence(
    group: SimilarConnectorPinGroup,
    observed: NetlistContract,
) -> dict[str, tuple[str, ...]]:
    category = connector_power_function_key(group.function)
    if category is None:
        return {}

    pin_functions = tuple(
        (pin, observed.pin_functions.get(pin) or "<unnamed>") for pin in sorted(group.pins)
    )
    has_compound_function = any(
        power_function_key(function) is None and connector_power_function_key(function) == category
        for _, function in pin_functions
    )
    if not has_compound_function:
        return {}

    return {
        "normalized_supply_category": (category,),
        "normalized_supply_category_sources": tuple(
            f"{pin}: native symbol function={function}; normalized supply category="
            f"{connector_power_function_key(function) or '<unclassified>'}"
            for pin, function in pin_functions
        ),
    }


@dataclass(frozen=True, slots=True)
class RepeatedConnectorPinScanEvidence:
    """One repeated-function scan bound to its normalized source and review context."""

    observed: NetlistContract
    reviewed_connector_pins: ConnectorMappedPinEvidenceByComponentPin
    declared_references: tuple[str, ...]
    peer_assignment_groups: ConnectorComparisonScopes
    return_comparison_groups: ConnectorComparisonScopes
    supply_comparison_groups: ConnectorComparisonScopes
    groups: tuple[SimilarConnectorPinGroup, ...]
    source_netlist: str = field(repr=False, compare=False)
    source_groups: tuple[str, ...] = field(repr=False, compare=False)

    def __init__(
        self,
        observed: NetlistContract,
        reviewed_connector_pins: ConnectorMappedPinEvidenceByComponentPin,
        declared_references: tuple[str, ...] = (),
        peer_assignment_groups: ConnectorComparisonScopes | None = None,
        return_comparison_groups: ConnectorComparisonScopes | None = None,
        supply_comparison_groups: ConnectorComparisonScopes | None = None,
    ) -> None:
        frozen_references = tuple(declared_references)
        frozen_pins = MappingProxyType(dict(reviewed_connector_pins))
        frozen_peer_groups = connector_comparison_scopes_by_reference(peer_assignment_groups)
        frozen_return_groups = connector_comparison_scopes_by_reference(return_comparison_groups)
        frozen_supply_groups = connector_comparison_scopes_by_reference(supply_comparison_groups)
        source_netlist = observed.model_dump_json()
        groups = similar_connector_pin_groups(
            observed,
            frozen_references,
            frozen_pins,
            frozen_peer_groups,
            return_comparison_groups=frozen_return_groups,
            supply_comparison_groups=frozen_supply_groups,
        )
        if observed.model_dump_json() != source_netlist:
            raise ValueError("Repeated connector pin source changed during scan capture")
        source_groups = tuple(group.model_dump_json() for group in groups)
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "reviewed_connector_pins", frozen_pins)
        object.__setattr__(self, "declared_references", frozen_references)
        object.__setattr__(self, "peer_assignment_groups", frozen_peer_groups)
        object.__setattr__(self, "return_comparison_groups", frozen_return_groups)
        object.__setattr__(self, "supply_comparison_groups", frozen_supply_groups)
        object.__setattr__(self, "groups", groups)
        object.__setattr__(self, "source_netlist", source_netlist)
        object.__setattr__(self, "source_groups", source_groups)
        self.validate_source()

    def validate_source(self) -> None:
        """Reject a changed netlist or mutated group after the scan was captured."""
        if self.observed.model_dump_json() != self.source_netlist:
            raise ValueError("Repeated connector pin scan is stale against the source netlist")
        if tuple(group.model_dump_json() for group in self.groups) != self.source_groups:
            raise ValueError("Repeated connector pin scan groups changed after source capture")


@dataclass(frozen=True, slots=True)
class RepeatedConnectorPinFindingEvidence:
    """A repeated-function finding retained with its complete native scan."""

    scan: RepeatedConnectorPinScanEvidence
    group: SimilarConnectorPinGroup
    pin_assignments: Mapping[str, tuple[str, ...]] = field(init=False)

    def __post_init__(self) -> None:
        self.scan.validate_source()
        if self.group not in self.scan.groups:
            raise ValueError("Repeated connector pin finding must belong to its exact source scan")
        object.__setattr__(
            self,
            "pin_assignments",
            MappingProxyType({pin: tuple(nets) for pin, nets in self.group.pins.items()}),
        )

    def validate_source(self) -> None:
        """Require the retained finding to remain part of the unchanged source scan."""
        self.scan.validate_source()
        if dict(self.group.pins) != dict(self.pin_assignments):
            raise ValueError("Repeated connector pin assignments changed after source capture")
        if self.group not in self.scan.groups:
            raise ValueError("Repeated connector pin finding is stale against its source scan")


def project_repeated_connector_pin_evidence(
    source: RepeatedConnectorPinFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project a repeated-function record and its role context to stable wire fields."""
    source.validate_source()
    evidence = dict(source.pin_assignments)
    evidence.update(
        connector_group_evidence(
            source.group,
            source.scan.observed,
            source.scan.reviewed_connector_pins,
        )
    )
    return CandidateEvidenceProjection(
        rule_id="connector.repeated_pin_function",
        evidence=evidence,
    )


@dataclass(frozen=True, slots=True)
class RepeatedConnectorPinCandidate(Candidate):
    """Internal repeated-function finding retaining its scan and role context."""

    source_evidence: RepeatedConnectorPinFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: RepeatedConnectorPinFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> RepeatedConnectorPinCandidate:
        projection = project_repeated_connector_pin_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_repeated_connector_pin_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("Repeated connector pin rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("Repeated connector pin evidence must match its source projection")


ConnectorPeerPinAssignmentSource: TypeAlias = (
    ConnectorPeerPinAssignmentOutlier | ConnectorPeerPinAssignmentDivergence
)


@dataclass(frozen=True, slots=True, init=False)
class ConnectorPeerPinAssignmentScanEvidence:
    """One connector peer scan bound to the exact netlist and authored scopes."""

    observed: NetlistContract
    declared_references: tuple[str, ...]
    peer_assignment_groups: ConnectorComparisonScopes | None
    outlier_findings: tuple[ConnectorPeerPinAssignmentOutlier, ...]
    divergence_findings: tuple[ConnectorPeerPinAssignmentDivergence, ...]
    source_netlist: str = field(repr=False, compare=False)

    def __init__(
        self,
        observed: NetlistContract,
        declared_references: tuple[str, ...] = (),
        peer_assignment_groups: ConnectorComparisonScopes | None = None,
    ) -> None:
        frozen_references = tuple(declared_references)
        frozen_groups = connector_comparison_scopes_by_reference(peer_assignment_groups)
        source_netlist = observed.model_dump_json()
        outlier_findings = connector_peer_pin_assignment_outliers(
            observed,
            frozen_references,
            frozen_groups,
        )
        divergence_findings = connector_peer_pin_assignment_divergences(
            observed,
            frozen_references,
            frozen_groups,
        )
        if observed.model_dump_json() != source_netlist:
            raise ValueError("Connector peer source changed during native scan capture")
        object.__setattr__(self, "observed", observed)
        object.__setattr__(self, "declared_references", frozen_references)
        object.__setattr__(self, "peer_assignment_groups", frozen_groups)
        object.__setattr__(self, "outlier_findings", outlier_findings)
        object.__setattr__(self, "divergence_findings", divergence_findings)
        object.__setattr__(self, "source_netlist", source_netlist)

    def validate_source(self) -> None:
        """Reject reports after the retained native netlist has changed."""
        if self.observed.model_dump_json() != self.source_netlist:
            raise ValueError("Connector peer findings are stale against the source netlist")


@dataclass(frozen=True, slots=True)
class ConnectorPeerPinAssignmentFindingEvidence:
    """One peer finding retained with its complete native connector scan."""

    scan: ConnectorPeerPinAssignmentScanEvidence
    finding: ConnectorPeerPinAssignmentSource

    def __post_init__(self) -> None:
        self.validate_source()

    def validate_source(self) -> None:
        """Require this finding to belong to the retained source scan."""
        self.scan.validate_source()
        if (
            self.finding not in self.scan.outlier_findings
            and self.finding not in self.scan.divergence_findings
        ):
            raise ValueError("Connector peer finding must match its exact source scan")


def project_connector_peer_pin_assignment_evidence(
    source: ConnectorPeerPinAssignmentFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project a typed outlier or divergence record without losing peer identity."""
    source.validate_source()
    finding = source.finding
    evidence = dict(finding.assignments)
    if isinstance(finding, ConnectorPeerPinAssignmentOutlier):
        rule_id = "connector.peer_pin_assignment_outlier"
        evidence["symbol"] = (
            finding.peer_symbols if finding.peer_identity_basis == "part_id" else (finding.symbol,)
        )
        evidence["pin_number"] = (finding.pin_number,)
        evidence["outlier_pins"] = finding.outlier_pins
    else:
        rule_id = "connector.peer_pin_assignment_divergence"
        evidence["symbol"] = (
            finding.peer_symbols if finding.peer_identity_basis == "part_id" else (finding.symbol,)
        )
        evidence["pin_number"] = (finding.pin_number,)
        evidence["missing_pin_function_pins"] = finding.missing_function_pins

    if finding.peer_identity_basis == "part_id":
        evidence["peer_identity_basis"] = ("part_id",)
        evidence["peer_identity"] = (finding.peer_identity,)
        evidence["peer_symbols"] = finding.peer_symbols
    if finding.peer_assignment_group is not None:
        evidence["peer_assignment_group"] = (finding.peer_assignment_group,)
        evidence["peer_assignment_basis"] = finding.peer_assignment_basis
    return CandidateEvidenceProjection(rule_id=rule_id, evidence=evidence)


@dataclass(frozen=True, slots=True)
class ConnectorPeerPinAssignmentCandidate(Candidate):
    """Internal generic connector peer finding retaining its typed scan record."""

    source_evidence: ConnectorPeerPinAssignmentFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorPeerPinAssignmentFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> ConnectorPeerPinAssignmentCandidate:
        projection = project_connector_peer_pin_assignment_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_peer_pin_assignment_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id:
            raise ValueError("Connector peer pin rule must match its source evidence")
        if self.evidence != projection.evidence:
            raise ValueError("Connector peer pin evidence must match its source projection")
