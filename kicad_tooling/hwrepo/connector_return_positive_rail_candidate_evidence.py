"""Typed, source-bound evidence for connector returns assigned to positive rails."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorMappedPinEvidence,
)
from .connector_identity import (
    connector_candidate_references,
    is_return_function,
    is_shield_function,
    pin_function_is_generic,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_exact_pin_net_index
from .resistor_paths import positive_power_nets

RULE_ID: DesignLintRuleId = "connector.return_pin_on_positive_rail"
REVIEW_MESSAGE = (
    "This connector pin is identified as a ground/return and is assigned to a "
    "net recognized as a positive supply. Review the approved connector pinout "
    "and net intent; native names and source-matched roles are review evidence, "
    "not proof of electrical potential or required connectivity."
)
_POSITIVE_RAIL_EVIDENCE = "positive_rail=recognized_by_net_name_or_attached_pin_function"


@dataclass(frozen=True, slots=True)
class NativeConnectorReturnRole:
    """The native symbol function identifies this connector pin as return."""

    function: str

    @property
    def report_evidence(self) -> str:
        """Return the stable evidence string for a native return function."""
        return f"native_function={self.function}"


@dataclass(frozen=True, slots=True)
class MappedConnectorReturnRole:
    """A complete source-matched interface mapping assigns this pin the return role."""

    pin_evidence: ConnectorMappedPinEvidence

    @property
    def report_evidence(self) -> str:
        """Return the stable evidence string for a mapped interface return role."""
        return (
            "source_matched_interface_role=return;"
            f"interface_pin={self.pin_evidence.interface_pin_number};"
            f"signal={self.pin_evidence.interface_signal}"
        )


ConnectorReturnRole: TypeAlias = NativeConnectorReturnRole | MappedConnectorReturnRole


def connector_return_positive_rail_role(
    function: str | None,
    mapped: ConnectorMappedPinEvidence | None,
) -> ConnectorReturnRole | None:
    """Retain the existing native-first return-role classification."""
    if is_return_function(function or ""):
        return NativeConnectorReturnRole(function or "")
    if mapped is not None and mapped.role == "return" and pin_function_is_generic(function):
        return MappedConnectorReturnRole(mapped)
    return None


@dataclass(frozen=True, slots=True)
class ConnectorReturnPositiveRailSource:
    """Retain the observed netlist and mapped role behind one return-to-rail candidate."""

    observed: NetlistContract
    connector_coverage: ConnectorCoverageReport | None
    reviewed_connector_references: tuple[str, ...]
    netlist_sha256: Digest | None
    pin: str
    assigned_net: str
    role: ConnectorReturnRole

    def __post_init__(self) -> None:
        reference, separator, _pin_number = self.pin.rpartition(".")
        if not separator:
            raise ValueError("Connector return evidence must name a component pin")

        mapped_pins = source_matched_connector_pin_evidence(
            self.observed,
            self.connector_coverage,
        )
        mapped_references = tuple(pin.rsplit(".", 1)[0] for pin in mapped_pins)
        connector_references = {
            item.casefold()
            for item in connector_candidate_references(
                self.observed,
                (*self.reviewed_connector_references, *mapped_references),
            )
        }
        if reference.casefold() not in connector_references:
            raise ValueError("Connector return evidence must match a current connector identity")
        if reference.casefold() in {item.casefold() for item in self.observed.dnp_components}:
            raise ValueError("Connector return evidence cannot target a DNP connector")

        function = self.observed.pin_functions.get(self.pin)
        if is_shield_function(function or ""):
            raise ValueError("Connector return evidence cannot target a shield pin")
        current_role = connector_return_positive_rail_role(function, mapped_pins.get(self.pin))
        if current_role != self.role:
            raise ValueError("Connector return role must match current native or mapped evidence")

        assignments = netlist_exact_pin_net_index(self.observed)
        if assignments.get(self.pin) != frozenset({self.assigned_net}):
            raise ValueError("Connector return assignment must match one current exported net")
        if self.assigned_net not in positive_power_nets(self.observed):
            raise ValueError("Connector return assignment must match a recognized positive rail")

    @property
    def subject(self) -> str:
        """Return the stable finding subject derived from the retained pin and net."""
        return f"{self.pin}: return assigned to {self.assigned_net}"

    @property
    def role_evidence(self) -> str:
        """Render the established native-function or mapped-role evidence string."""
        return self.role.report_evidence


def project_connector_return_positive_rail_evidence(
    source: ConnectorReturnPositiveRailSource,
) -> CandidateEvidenceProjection:
    """Project validated source evidence into the existing report mapping."""
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            source.pin: (
                source.role_evidence,
                f"assigned_net={source.assigned_net}",
                _POSITIVE_RAIL_EVIDENCE,
            )
        },
    )


@dataclass(frozen=True, slots=True)
class ConnectorReturnPositiveRailCandidate(Candidate):
    """Candidate whose report fields are checked against retained source evidence."""

    source_evidence: ConnectorReturnPositiveRailSource

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorReturnPositiveRailSource,
    ) -> ConnectorReturnPositiveRailCandidate:
        projection = project_connector_return_positive_rail_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=source_evidence.subject,
            message=REVIEW_MESSAGE,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_return_positive_rail_evidence(self.source_evidence)
        if (
            self.rule_id != projection.rule_id
            or self.subject != self.source_evidence.subject
            or self.message != REVIEW_MESSAGE
            or self.evidence != projection.evidence
        ):
            raise ValueError("Connector return candidate must match its retained source")
