"""Typed source evidence for mapped connector signal and net relationships."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypeAlias

from .connector_coverage import source_matched_connector_pin_evidence
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import pin_function_is_generic
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

MappedConnectorSignalRuleId: TypeAlias = Literal[
    "connector.mapped_signals_share_net",
    "connector.mapped_signals_split_nets",
]
MAPPED_SIGNALS_SHARE_NET_RULE_ID: MappedConnectorSignalRuleId = "connector.mapped_signals_share_net"
MAPPED_SIGNALS_SPLIT_NETS_RULE_ID: MappedConnectorSignalRuleId = (
    "connector.mapped_signals_split_nets"
)


def source_matched_generic_connector_signal_contacts(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport | None,
) -> tuple[ConnectorMappedPinEvidence, ...]:
    """Return current, fitted, generic signal contacts with one assigned net."""
    if (
        coverage is None
        or coverage.status != "COMPLETE"
        or coverage.interface_catalog_sha256 is None
    ):
        return ()

    dnp_references = {reference.casefold() for reference in observed.dnp_components}
    contacts: list[ConnectorMappedPinEvidence] = []
    for pin, mapped in sorted(source_matched_connector_pin_evidence(observed, coverage).items()):
        reference, separator, _pin_number = pin.rpartition(".")
        if (
            not separator
            or mapped.role != "signal"
            or mapped.unconnected_reason is not None
            or (mapped.electrical_type or "").casefold() == "no_connect"
            or reference.casefold() in dnp_references
            or not pin_function_is_generic(mapped.symbol_function)
            or len(mapped.nets) != 1
            or not mapped.interface_signal.strip()
        ):
            continue
        contacts.append(mapped)
    return tuple(contacts)


@dataclass(frozen=True, slots=True)
class MappedConnectorSignalFindingEvidence:
    """A rule-specific signal/net relationship bound to exact source records."""

    observed: NetlistContract
    coverage: ConnectorCoverageReport
    rule_id: MappedConnectorSignalRuleId
    component_reference: str
    contacts: tuple[ConnectorMappedPinEvidence, ...]

    def __post_init__(self) -> None:
        if self.coverage.status != "COMPLETE" or not self.coverage.interface_catalog_sha256:
            raise ValueError("Mapped signal findings require complete catalog evidence")
        if not self.component_reference or len(self.contacts) < 2:
            raise ValueError("Mapped signal findings require a component and multiple contacts")
        if self.contacts != tuple(sorted(self.contacts, key=lambda item: item.component_pin)):
            raise ValueError("Mapped signal contacts must be sorted by component pin")
        pins = tuple(item.component_pin for item in self.contacts)
        if len(pins) != len(set(pins)):
            raise ValueError("Mapped signal findings cannot repeat a component pin")

        current = source_matched_generic_connector_signal_contacts(self.observed, self.coverage)
        current_by_pin = {item.component_pin: item for item in current}
        references = {item.component_pin.rpartition(".")[0] for item in self.contacts}
        if self.rule_id == MAPPED_SIGNALS_SHARE_NET_RULE_ID:
            reference_matches = references == {self.component_reference}
        else:
            reference_matches = bool(references) and all(
                reference.casefold() == self.component_reference.casefold()
                for reference in references
            )
        if not reference_matches:
            raise ValueError("Mapped signal contacts must belong to the selected component")
        if any(current_by_pin.get(item.component_pin) != item for item in self.contacts):
            raise ValueError("Mapped signal contacts must match current fitted connector evidence")

        signal_names = {item.interface_signal.strip().casefold() for item in self.contacts}
        assigned_nets = {net for item in self.contacts for net in item.nets}
        if self.rule_id == MAPPED_SIGNALS_SHARE_NET_RULE_ID:
            if len(signal_names) < 2 or len(assigned_nets) != 1:
                raise ValueError("Distinct mapped signals must share exactly one native net")
        elif len(signal_names) != 1 or len(pins) < 2 or len(assigned_nets) < 2:
            raise ValueError("Repeated mapped signals must span multiple native nets")

    @property
    def interface_signals(self) -> tuple[str, ...]:
        """Return deterministic display names for this rule's mapped signals."""
        names_by_key: dict[str, str] = {}
        for contact in self.contacts:
            name = contact.interface_signal.strip()
            key = name.casefold()
            current = names_by_key.get(key)
            if current is None or name < current:
                names_by_key[key] = name
        return tuple(sorted(names_by_key.values(), key=lambda name: (name.casefold(), name)))

    @property
    def component_pins(self) -> tuple[str, ...]:
        return tuple(sorted(item.component_pin for item in self.contacts))

    @property
    def assigned_nets(self) -> tuple[str, ...]:
        return tuple(sorted({net for item in self.contacts for net in item.nets}))


def project_mapped_connector_signal_evidence(
    source: MappedConnectorSignalFindingEvidence,
) -> CandidateEvidenceProjection:
    """Project source-bound records to the existing stable report fields."""
    return CandidateEvidenceProjection(
        rule_id=source.rule_id,
        evidence={
            "component_reference": (source.component_reference,),
            "component_pin": source.component_pins,
            "interface_signal": source.interface_signals,
            "interface_role": ("signal",),
            "assigned_nets": source.assigned_nets,
            "interface_catalog_sha256": (str(source.coverage.interface_catalog_sha256),),
        },
    )


@dataclass(frozen=True, slots=True)
class MappedConnectorSignalCandidate(Candidate):
    """Candidate preserving the source records behind a mapped signal review."""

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
