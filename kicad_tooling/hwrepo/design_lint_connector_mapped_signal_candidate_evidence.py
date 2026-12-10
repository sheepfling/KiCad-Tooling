"""Typed source evidence and report projections for mapped signal contacts."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypeAlias

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import pin_function_is_generic
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

MappedSignalCandidateRuleId: TypeAlias = Literal[
    "connector.mapped_signals_share_net",
    "connector.mapped_signals_split_nets",
]


@dataclass(frozen=True, slots=True)
class MappedConnectorSignalFindingEvidence:
    """Current source-matched generic signal contacts for one mapped-signal finding."""

    observed: NetlistContract
    coverage: ConnectorCoverageReport
    rule_id: MappedSignalCandidateRuleId
    reference: str
    contacts: tuple[ConnectorMappedPinEvidence, ...]

    def __post_init__(self) -> None:
        contacts = tuple(self.contacts)
        object.__setattr__(self, "contacts", contacts)
        if self.coverage.status != "COMPLETE" or self.coverage.interface_catalog_sha256 is None:
            raise ValueError("Mapped signal findings require complete catalog-bound coverage")
        if not self.reference or not contacts:
            raise ValueError("Mapped signal findings require a connector and pin contacts")
        if contacts != tuple(sorted(contacts, key=lambda item: item.component_pin)):
            raise ValueError("Mapped signal contacts must be sorted by component pin")
        pins = tuple(item.component_pin for item in contacts)
        if len(pins) != len(set(pins)):
            raise ValueError("Mapped signal findings cannot repeat a component pin")

        current = source_matched_connector_pin_evidence(self.observed, self.coverage)
        dnp_references = {item.casefold() for item in self.observed.dnp_components}
        for contact in contacts:
            contact_reference, separator, _pin_number = contact.component_pin.rpartition(".")
            if not separator or contact_reference.casefold() != self.reference.casefold():
                raise ValueError("Mapped signal contacts must belong to the selected connector")
            if current.get(contact.component_pin) != contact:
                raise ValueError(
                    "Mapped signal contacts must match current source-matched coverage"
                )
            if contact_reference.casefold() in dnp_references:
                raise ValueError("Unpopulated connectors cannot support mapped signal findings")
            if contact.role != "signal" or contact.unconnected_reason is not None:
                raise ValueError("Mapped signal findings require connected signal-role contacts")
            if not pin_function_is_generic(contact.symbol_function):
                raise ValueError("Mapped signal findings require generic native pin functions")
            if len(contact.nets) != 1:
                raise ValueError("Mapped signal findings require one native net per contact")

        if self.rule_id == "connector.mapped_signals_share_net":
            if len({item.nets[0] for item in contacts}) != 1:
                raise ValueError("Shared-net findings require one common native net")
            if len(self.signal_names) < 2:
                raise ValueError("Shared-net findings require distinct mapped signal names")
        elif len(self.signal_names) != 1 or len(self.assigned_nets) < 2:
            raise ValueError("Split-net findings require one repeated signal across distinct nets")

    @property
    def component_pins(self) -> tuple[str, ...]:
        """Return the stable native component-pin list."""
        return tuple(item.component_pin for item in self.contacts)

    @property
    def signal_names(self) -> tuple[str, ...]:
        """Return case-insensitive unique names using the existing report ordering."""
        names_by_key: dict[str, str] = {}
        for contact in self.contacts:
            name = contact.interface_signal.strip()
            if not name:
                continue
            key = name.casefold()
            current = names_by_key.get(key)
            if current is None or name < current:
                names_by_key[key] = name
        return tuple(sorted(names_by_key.values(), key=lambda name: (name.casefold(), name)))

    @property
    def assigned_nets(self) -> tuple[str, ...]:
        """Return the stable native-net list for this finding."""
        return tuple(sorted({item.nets[0] for item in self.contacts}))


def project_mapped_connector_signal_evidence(
    source: MappedConnectorSignalFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project typed source records into the stable candidate report fields."""
    return CandidateEvidenceProjection(
        rule_id=source.rule_id,
        evidence={
            "component_reference": (source.reference,),
            "component_pin": source.component_pins,
            "interface_signal": source.signal_names,
            "interface_role": ("signal",),
            "assigned_nets": source.assigned_nets,
            "interface_catalog_sha256": (str(source.coverage.interface_catalog_sha256),),
        },
    )


@dataclass(frozen=True, slots=True)
class MappedConnectorSignalCandidate(Candidate):
    """Candidate retaining the source records behind mapped-signal evidence."""

    source_evidence: MappedConnectorSignalFindingEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: MappedConnectorSignalFindingEvidence,
        *,
        subject: str,
        message: str,
    ) -> MappedConnectorSignalCandidate:
        projection = project_mapped_connector_signal_evidence(source_evidence)
        return cls(
            rule_id=projection.rule_id,
            subject=subject,
            message=message,
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_mapped_connector_signal_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Mapped signal fields must match their typed source projection")
