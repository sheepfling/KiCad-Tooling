"""Review mapped connector contacts whose assigned net lacks a fitted board endpoint."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_coverage_models import ConnectorCoverageReport, ConnectorMappedPinEvidence
from .connector_identity import connector_candidate_references
from .connector_mapped_role_contacts import source_matched_role_contacts
from .connector_peer_pin_models import ConnectorPinRole
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    ambiguous_native_pin_spellings,
    ambiguous_native_pins,
    contradictory_native_pins,
    netlist_pin_inventory_contains,
    netlist_pin_net_assignments,
)

RULE_ID: DesignLintRuleId = "connector.board_side_endpoint_missing"


def unbacked_connector_contacts(
    observed: NetlistContract,
    coverage: ConnectorCoverageReport,
    roles: tuple[ConnectorPinRole, ...] = ("supply", "return"),
) -> tuple[ConnectorMappedPinEvidence, ...]:
    connectors = {
        ref.casefold()
        for ref in connector_candidate_references(
            observed, tuple(entry.reference for entry in coverage.entries)
        )
    }
    dnp = {ref.casefold() for ref in observed.dnp_components}
    assignments = netlist_pin_net_assignments(observed)
    unreliable = (
        ambiguous_native_pins(observed)
        | contradictory_native_pins(observed)
        | ambiguous_native_pin_spellings(observed)
    )
    no_connect = {
        pin.casefold()
        for pin, electrical_type in observed.pin_electrical_types.items()
        if electrical_type.casefold() == "no_connect"
    }
    symbols = casefolded_unique_index(observed.component_symbols)
    components = casefolded_unique_index({ref: ref for ref in observed.components})
    symbol_refs = casefolded_unique_index({ref: ref for ref in observed.component_symbols})
    inventory_refs = casefolded_unique_index({ref: ref for ref in observed.component_pin_numbers})
    results: list[ConnectorMappedPinEvidence] = []
    for role in roles:
        for contact in source_matched_role_contacts(observed, coverage, role):
            net = contact.nets[0]
            peers = tuple(
                pin
                for pin in observed.nets.get(net, ())
                if pin.casefold() != contact.component_pin.casefold()
            )
            uncertain = False
            board_endpoint = False
            for pin in peers:
                reference = pin.rpartition(".")[0].casefold()
                if pin.casefold() in no_connect:
                    continue
                if pin.casefold() in unreliable:
                    uncertain = True
                    continue
                if reference in dnp or reference in connectors:
                    continue
                symbol = symbols.get(reference)
                if symbol is not None and symbol.casefold().startswith("power:"):
                    continue
                if (
                    reference not in components
                    or symbol is None
                    or components.get(reference) != pin.rpartition(".")[0]
                    or symbol_refs.get(reference) != pin.rpartition(".")[0]
                    or inventory_refs.get(reference) != pin.rpartition(".")[0]
                    or netlist_pin_inventory_contains(observed, pin) is not True
                    or len(assignments.get(pin.casefold(), ())) != 1
                ):
                    uncertain = True
                else:
                    board_endpoint = True
            if not board_endpoint and not uncertain:
                results.append(contact)
    return tuple(sorted(results, key=lambda item: item.component_pin))


@dataclass(frozen=True, slots=True)
class ConnectorBoardSideEvidence:
    """One mapped contact and the native source that supports its review."""

    observed: NetlistContract
    coverage: ConnectorCoverageReport
    contact: ConnectorMappedPinEvidence

    def __post_init__(self) -> None:
        if self.contact not in unbacked_connector_contacts(self.observed, self.coverage):
            raise ValueError("Board-side contact evidence must match the current source")


def project_connector_board_side_evidence(
    source: ConnectorBoardSideEvidence,
) -> CandidateEvidenceProjection:
    """Project the contact and exact net without asserting required connectivity."""
    contact = source.contact
    return CandidateEvidenceProjection(
        rule_id=RULE_ID,
        evidence={
            "contact": (contact.component_pin,),
            "role": (str(contact.role),),
            "net": contact.nets,
            "interface_pin": (contact.interface_pin_number,),
            "interface_catalog_sha256": (str(source.coverage.interface_catalog_sha256),),
            "native_peers": tuple(
                sorted(set(source.observed.nets[contact.nets[0]]) - {contact.component_pin})
            ),
        },
    )


@dataclass(frozen=True, slots=True)
class ConnectorBoardSideCandidate(Candidate):
    """A candidate whose projected fields remain bound to the native source."""

    source_evidence: ConnectorBoardSideEvidence

    @classmethod
    def from_source(cls, source: ConnectorBoardSideEvidence) -> ConnectorBoardSideCandidate:
        contact = source.contact
        projection = project_connector_board_side_evidence(source)
        return cls(
            rule_id=projection.rule_id,
            subject=f"{contact.component_pin}: no fitted board-side endpoint on {contact.nets[0]}",
            message=(
                "The mapped supply or return contact has no other fitted non-connector, "
                "non-power-symbol endpoint on its native net. Review whether an external "
                "connection, test point, isolation, or missing board connection is intended."
            ),
            evidence=projection.evidence,
            source_evidence=source,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = project_connector_board_side_evidence(self.source_evidence)
        if self.rule_id != projection.rule_id or self.evidence != projection.evidence:
            raise ValueError("Board-side candidate fields must match source evidence")


def connector_board_side_candidates(
    observed: NetlistContract, coverage: ConnectorCoverageReport | None
) -> tuple[Candidate, ...]:
    """Ask whether a mapped supply/return net needs a board-side endpoint."""
    if coverage is None:
        return ()
    return tuple(
        ConnectorBoardSideCandidate.from_source(
            ConnectorBoardSideEvidence(observed, coverage, contact)
        )
        for contact in unbacked_connector_contacts(observed, coverage)
    )
