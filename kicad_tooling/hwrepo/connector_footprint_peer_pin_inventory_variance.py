"""Review exact-part connector peers with different native pin inventories."""

from __future__ import annotations

from dataclasses import dataclass

from .casefold_mapping_lookup import lookup_unique_casefold
from .connector_footprint_peer_groups import (
    ConnectorFootprintPeerGroup,
    connector_footprint_peer_candidate_groups,
    observed_connector_pin_numbers,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import netlist_pin_net_index

RULE_ID: DesignLintRuleId = "connector.footprint_peer_pin_inventory_variance_part_id"


@dataclass(frozen=True, slots=True)
class ConnectorPeerPinInventoryObservation:
    """One fitted peer's current native symbol and complete numbered-pin set."""

    reference: str
    symbol: str
    pin_numbers: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ConnectorPeerPinInventoryEvidence:
    """Source rows needed to reconstruct one exact-part inventory comparison."""

    observed: NetlistContract
    group: ConnectorFootprintPeerGroup
    observations: tuple[ConnectorPeerPinInventoryObservation, ...]
    declared_references: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "observations", tuple(self.observations))
        object.__setattr__(self, "declared_references", tuple(self.declared_references))
        current_groups = connector_footprint_peer_candidate_groups(
            self.observed,
            self.declared_references,
            include_part_id_peers=True,
        )
        if self.group not in current_groups:
            raise ValueError("Connector peer inventory evidence must match the current peer scope")
        current = _peer_pin_inventory_observations(self.observed, self.group)
        if current is None or current != self.observations or not _has_inventory_variance(current):
            raise ValueError("Connector peer inventory evidence must match current native pin rows")

    @property
    def differing_pin_numbers(self) -> tuple[str, ...]:
        """Return pins present in some, but not all, compared native symbols."""
        peer_count = len(self.observations)
        presence_counts: dict[str, int] = {}
        display_numbers: dict[str, str] = {}
        for item in self.observations:
            peer_numbers = {number.casefold() for number in item.pin_numbers}
            for number in peer_numbers:
                presence_counts[number] = presence_counts.get(number, 0) + 1
            for number in item.pin_numbers:
                display_numbers[number.casefold()] = number
        return tuple(
            display_numbers[number]
            for number in sorted(
                (number for number, count in presence_counts.items() if count < peer_count),
                key=lambda item: (item, item),
            )
        )

    @property
    def projection(self) -> CandidateEvidenceProjection:
        """Derive stable report fields only from validated source rows."""
        assignments = netlist_pin_net_index(self.observed)
        present_by_number = {
            number.casefold(): tuple(
                item.reference
                for item in self.observations
                if number.casefold() in {pin.casefold() for pin in item.pin_numbers}
            )
            for number in self.differing_pin_numbers
        }
        assignment_rows: list[str] = []
        for number in self.differing_pin_numbers:
            present_references = set(present_by_number[number.casefold()])
            for item in self.observations:
                if item.reference not in present_references:
                    assignment = "<absent>"
                else:
                    nets = tuple(
                        sorted(assignments.get(f"{item.reference}.{number}".casefold(), ()))
                    )
                    assignment = ",".join(nets) if nets else "<open>"
                assignment_rows.append(f"{item.reference}.{number}={assignment}")
        assert self.group.part_id is not None
        return CandidateEvidenceProjection(
            rule_id=RULE_ID,
            evidence={
                "value": (self.group.value,),
                "footprint": (self.group.footprint,),
                "part_id": (self.group.part_id,),
                "peer_identity_basis": ("part_id",),
                "symbols": tuple(f"{item.reference}={item.symbol}" for item in self.observations),
                "pin_inventories": tuple(
                    f"{item.reference}=[{','.join(item.pin_numbers)}]" for item in self.observations
                ),
                "differing_pin_numbers": self.differing_pin_numbers,
                "assignments_at_differing_pins": tuple(assignment_rows),
            },
        )


@dataclass(frozen=True, slots=True)
class ConnectorPeerPinInventoryCandidate(Candidate):
    """Candidate whose message and evidence are bound to native peer rows."""

    source_evidence: ConnectorPeerPinInventoryEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorPeerPinInventoryEvidence,
    ) -> ConnectorPeerPinInventoryCandidate:
        projection = source_evidence.projection
        return cls(
            rule_id=projection.rule_id,
            subject=(
                f"{source_evidence.group.value} [{source_evidence.group.footprint}] "
                f"PART_ID {source_evidence.group.part_id}"
            ),
            message=_candidate_message(),
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = self.source_evidence.projection
        expected_subject = (
            f"{self.source_evidence.group.value} [{self.source_evidence.group.footprint}] "
            f"PART_ID {self.source_evidence.group.part_id}"
        )
        if (
            self.rule_id != RULE_ID
            or self.subject != expected_subject
            or self.message != _candidate_message()
            or self.evidence != projection.evidence
        ):
            raise ValueError("Connector peer inventory finding must match its native source rows")


def connector_footprint_peer_pin_inventory_variances(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
) -> tuple[Candidate, ...]:
    """Review exact-part connector peers whose distinct symbols expose different pin sets.

    Exact PART_ID, value, footprint, fitted state, and distinct native symbols
    narrow the comparison. The finding only asks reviewers to compare the
    symbols and approved physical pinout; it never infers an expected pin or
    connection. Projects must opt in because peers may intentionally use
    different symbol representations.
    """
    candidates: list[Candidate] = []
    groups = connector_footprint_peer_candidate_groups(
        observed,
        declared_references,
        include_part_id_peers=True,
    )
    for group in groups:
        if group.part_id is None:
            continue
        observations = _peer_pin_inventory_observations(observed, group)
        if observations is None or not _has_inventory_variance(observations):
            continue
        evidence = ConnectorPeerPinInventoryEvidence(
            observed=observed,
            group=group,
            observations=observations,
            declared_references=declared_references,
        )
        candidates.append(ConnectorPeerPinInventoryCandidate.from_source_evidence(evidence))
    return tuple(
        sorted(
            candidates,
            key=lambda item: (
                item.subject.casefold(),
                item.subject,
                tuple(item.evidence["part_id"]),
            ),
        )
    )


def _peer_pin_inventory_observations(
    observed: NetlistContract,
    group: ConnectorFootprintPeerGroup,
) -> tuple[ConnectorPeerPinInventoryObservation, ...] | None:
    symbols: list[ConnectorPeerPinInventoryObservation] = []
    assigned_or_described = observed_connector_pin_numbers(observed)
    for reference in group.references:
        symbol = lookup_unique_casefold(observed.component_symbols, reference)
        raw_numbers = lookup_unique_casefold(observed.component_pin_numbers, reference)
        if symbol is None or raw_numbers is None or not raw_numbers:
            return None
        numbers = tuple(str(number).strip() for number in raw_numbers)
        normalized = tuple(number.casefold() for number in numbers)
        if (
            any(not number for number in numbers)
            or len(set(normalized)) != len(normalized)
            or not assigned_or_described.get(reference.casefold(), set()).issubset(set(normalized))
        ):
            return None
        symbols.append(
            ConnectorPeerPinInventoryObservation(
                reference=reference,
                symbol=symbol,
                pin_numbers=tuple(sorted(numbers, key=lambda item: (item.casefold(), item))),
            )
        )
    return tuple(symbols)


def _has_inventory_variance(
    observations: tuple[ConnectorPeerPinInventoryObservation, ...],
) -> bool:
    inventories = tuple(
        frozenset(number.casefold() for number in item.pin_numbers) for item in observations
    )
    return len(inventories) > 1 and len(set(inventories)) > 1


def _candidate_message() -> str:
    return (
        "Fitted connector peers with the same exact PART_ID, value, and footprint use distinct "
        "native symbols with different numbered-pin inventories. Compare the symbol library "
        "entries and approved physical pinout for a missing or intentionally omitted symbol pin. "
        "These identity clues do not prove that either symbol is wrong or that a pin should be "
        "connected."
    )
