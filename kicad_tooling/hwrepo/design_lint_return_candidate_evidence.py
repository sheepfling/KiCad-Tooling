"""Typed source projections for connector and net return-domain findings."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TypeAlias, cast

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport
from .connector_identity import (
    connector_candidate_references,
    is_return_function,
    is_shield_function,
    pin_function_is_generic,
)
from .connector_return_pins import ConnectorReturnCoverage
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .resistor_paths import positive_power_nets
from .return_net_models import ReturnNetGroup
from .return_nets import return_label_groups_without_pin_roles, return_net_groups


@dataclass(frozen=True, slots=True)
class ConnectorNoReturnEvidence:
    """Connector scan coverage and any return-like labels needing role review."""

    coverage: ConnectorReturnCoverage
    return_named_net_candidates: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "return_named_net_candidates",
            tuple(self.return_named_net_candidates),
        )


@dataclass(frozen=True, slots=True)
class NumberedReturnEvidence:
    """A numbered return group replayable against its normalized native netlist."""

    observed: NetlistContract
    group: ReturnNetGroup

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the retained group to match the current native netlist."""
        observed = cast(NetlistContract, getattr(self, "observed", None))
        group = cast(ReturnNetGroup, getattr(self, "group", None))
        if not isinstance(observed, NetlistContract) or not isinstance(group, ReturnNetGroup):
            raise TypeError("Numbered return evidence requires a native netlist and return group")
        if group not in return_net_groups(observed):
            raise ValueError("Numbered return evidence must match a group in the current netlist")


@dataclass(frozen=True, slots=True)
class UnroledReturnLabelsEvidence:
    """An unroled return-label group replayable against its native netlist."""

    observed: NetlistContract
    group: ReturnNetGroup

    def __post_init__(self) -> None:
        self.validate_current_source()

    def validate_current_source(self) -> None:
        """Require the retained group to match the current native netlist."""
        observed = cast(NetlistContract, getattr(self, "observed", None))
        group = cast(ReturnNetGroup, getattr(self, "group", None))
        if not isinstance(observed, NetlistContract) or not isinstance(group, ReturnNetGroup):
            raise TypeError("Unroled return evidence requires a native netlist and return group")
        if group not in return_label_groups_without_pin_roles(observed):
            raise ValueError("Unroled return evidence must match a group in the current netlist")


@dataclass(frozen=True, slots=True)
class ConnectorPositiveRailEvidence:
    """One connector return assignment bound to its native and mapped source evidence."""

    observed: NetlistContract
    connector_coverage: ConnectorCoverageReport | None
    reviewed_connector_references: tuple[str, ...]
    pin: str
    net: str
    role_evidence: str

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "reviewed_connector_references",
            tuple(self.reviewed_connector_references),
        )
        self.validate_current_source()

    @property
    def subject(self) -> str:
        self.validate_current_source()
        return f"{self.pin}: return assigned to {self.net}"

    def validate_current_source(self) -> None:
        """Verify connector scope, the exact assignment, and its recognized positive rail."""
        observed = cast(NetlistContract, getattr(self, "observed", None))
        coverage = cast(ConnectorCoverageReport | None, getattr(self, "connector_coverage", None))
        if not self.pin.strip() or not self.net.strip():
            raise ValueError("Connector positive-rail evidence requires pin and net identities")

        mapped_pins = source_matched_connector_pin_evidence(observed, coverage)
        mapped_references = tuple(pin.rsplit(".", 1)[0] for pin in mapped_pins)
        connector_references = {
            reference.casefold()
            for reference in connector_candidate_references(
                observed,
                (*self.reviewed_connector_references, *mapped_references),
            )
        }
        reference, separator, _number = self.pin.rpartition(".")
        dnp_references = {item.casefold() for item in observed.dnp_components}
        if (
            not separator
            or reference.casefold() not in connector_references
            or reference.casefold() in dnp_references
            or reference not in observed.component_symbols
        ):
            raise ValueError("Connector positive-rail evidence requires a fitted connector pin")

        function = observed.pin_functions.get(self.pin)
        if is_shield_function(function or ""):
            raise ValueError("Shield pins cannot support connector return-to-rail evidence")
        mapped = mapped_pins.get(self.pin)
        native_return = is_return_function(function or "")
        if not native_return and not (
            mapped is not None and mapped.role == "return" and pin_function_is_generic(function)
        ):
            raise ValueError("Connector pin must have a native or source-matched return role")

        assignments = tuple(sorted(net for net, pins in observed.nets.items() if self.pin in pins))
        if assignments != (self.net,):
            raise ValueError("Connector return evidence must match one exact native net assignment")
        if self.net not in positive_power_nets(observed):
            raise ValueError("Connector return evidence must match a recognized positive rail")

        if native_return:
            expected_role_evidence = f"native_function={function}"
        elif mapped is not None:
            expected_role_evidence = (
                "source_matched_interface_role=return;"
                f"interface_pin={mapped.interface_pin_number};signal={mapped.interface_signal}"
            )
        else:
            raise ValueError("Connector mapped return evidence is unavailable")
        if self.role_evidence != expected_role_evidence:
            raise ValueError("Connector return role text must match the retained source evidence")


ReturnCandidateSource: TypeAlias = (
    ConnectorNoReturnEvidence
    | NumberedReturnEvidence
    | UnroledReturnLabelsEvidence
    | ConnectorPositiveRailEvidence
)

_CONNECTOR_NO_RETURN: DesignLintRuleId = "connector.no_connected_return"
_NUMBERED_RETURNS: DesignLintRuleId = "net.numbered_returns"
_UNROLED_RETURN_LABELS: DesignLintRuleId = "net.return_labels_without_pin_roles"
_CONNECTOR_POSITIVE_RAIL: DesignLintRuleId = "connector.return_pin_on_positive_rail"


def _string_tuples(values: Mapping[str, tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
    """Project typed pin/net mappings into the stable report value type."""
    return {str(key): tuple(str(value) for value in items) for key, items in values.items()}


def _return_group_nets(
    source: NumberedReturnEvidence | UnroledReturnLabelsEvidence,
) -> Mapping[str, tuple[str, ...]]:
    """Read the validated net group through its typed model boundary."""
    group = cast(ReturnNetGroup, getattr(source, "group", None))
    nets = cast(Mapping[str, tuple[str, ...]], getattr(group, "nets", None))
    return nets


def project_return_candidate_evidence(
    source: ReturnCandidateSource,
) -> CandidateEvidenceProjection:
    """Map a return-domain source variant to its established report fields."""
    if isinstance(source, ConnectorNoReturnEvidence):
        evidence = _string_tuples(source.coverage.pins)
        if source.return_named_net_candidates:
            evidence["return_named_net_candidates"] = source.return_named_net_candidates
        return CandidateEvidenceProjection(rule_id=_CONNECTOR_NO_RETURN, evidence=evidence)
    if isinstance(source, ConnectorPositiveRailEvidence):
        source.validate_current_source()
        return CandidateEvidenceProjection(
            rule_id=_CONNECTOR_POSITIVE_RAIL,
            evidence={
                source.pin: (
                    source.role_evidence,
                    f"assigned_net={source.net}",
                    "positive_rail=recognized_by_net_name_or_attached_pin_function",
                )
            },
        )
    if isinstance(source, NumberedReturnEvidence):
        source.validate_current_source()
        return CandidateEvidenceProjection(
            rule_id=_NUMBERED_RETURNS,
            evidence=_string_tuples(_return_group_nets(source)),
        )
    if isinstance(source, UnroledReturnLabelsEvidence):
        source.validate_current_source()
    return CandidateEvidenceProjection(
        rule_id=_UNROLED_RETURN_LABELS,
        evidence=_string_tuples(_return_group_nets(source)),
    )


@dataclass(frozen=True, slots=True)
class ReturnDomainCandidate(Candidate):
    """Return-domain finding retaining its connector or net-group scan source."""

    source_evidence: ReturnCandidateSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ReturnCandidateSource,
        *,
        subject: str,
        message: str,
    ) -> ReturnDomainCandidate:
        projection = project_return_candidate_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        source: (
            ConnectorNoReturnEvidence
            | NumberedReturnEvidence
            | UnroledReturnLabelsEvidence
            | ConnectorPositiveRailEvidence
        ) = self.source_evidence
        projection = project_return_candidate_evidence(source)
        if isinstance(source, ConnectorPositiveRailEvidence):
            subject_matches = self.subject == source.subject
        elif isinstance(source, (NumberedReturnEvidence, UnroledReturnLabelsEvidence)):
            subject_matches = self.subject == source.group.stem
        else:
            subject_matches = True
        if (
            self.rule_id != projection.rule_id
            or self.evidence != projection.evidence
            or not subject_matches
        ):
            raise ValueError("Return candidate fields must match their typed source projection")
