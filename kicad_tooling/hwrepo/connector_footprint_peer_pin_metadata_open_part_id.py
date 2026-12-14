"""Review open connector contacts with exact-part peer metadata differences."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_footprint_peer_groups import (
    ConnectorFootprintPeerGroup,
    connector_footprint_peer_candidate_groups,
)
from .connector_footprint_peer_pin_function_support import (
    ConnectorFootprintPeerPinFunctionObservation,
    PeerPinFunctionRows,
    connector_footprint_peer_pin_function_rows,
)
from .connector_identity import pin_function_is_generic
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate, CandidateEvidenceProjection
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "connector.footprint_peer_pin_metadata_open_part_id"
UNANCHORED_RULE_ID: DesignLintRuleId = (
    "connector.footprint_peer_pin_metadata_open_part_id_without_anchor"
)


@dataclass(frozen=True, slots=True)
class ConnectorPeerMetadataOpenPartIdEvidence:
    """Native rows supporting one exact-part open-contact review candidate."""

    observed: NetlistContract
    group: ConnectorFootprintPeerGroup
    pin_number: str
    observations: tuple[ConnectorFootprintPeerPinFunctionObservation, ...]
    metadata_fields: tuple[str, ...]
    common_anchor_pin_numbers: tuple[str, ...]
    declared_references: tuple[str, ...] = ()
    rule_id: DesignLintRuleId = RULE_ID

    def __post_init__(self) -> None:
        object.__setattr__(self, "observations", tuple(self.observations))
        object.__setattr__(self, "metadata_fields", tuple(self.metadata_fields))
        object.__setattr__(self, "common_anchor_pin_numbers", tuple(self.common_anchor_pin_numbers))
        object.__setattr__(self, "declared_references", tuple(self.declared_references))
        if self.rule_id not in {RULE_ID, UNANCHORED_RULE_ID}:
            raise ValueError("Connector open-metadata evidence uses an unsupported rule")
        _validate_evidence(self)

    @property
    def projection(self) -> CandidateEvidenceProjection:
        """Project deterministic review fields from validated native peer rows."""
        assert self.group.part_id is not None
        return CandidateEvidenceProjection(
            rule_id=self.rule_id,
            evidence={
                "value": (self.group.value,),
                "footprint": (self.group.footprint,),
                "part_id": (self.group.part_id,),
                "peer_identity_basis": ("part_id",),
                "pin_number": (self.pin_number,),
                "metadata_fields": self.metadata_fields,
                "peer_pin_functions": tuple(
                    f"{item.pin}={item.function}" for item in self.observations
                ),
                "peer_pin_electrical_types": tuple(
                    f"{item.pin}={item.electrical_type}" for item in self.observations
                ),
                "assignments": tuple(
                    f"{item.pin}={item.nets[0] if item.nets else '<open>'}"
                    for item in self.observations
                ),
                "open_references": tuple(
                    item.reference for item in self.observations if not item.nets
                ),
                "assigned_references": tuple(
                    item.reference for item in self.observations if item.nets
                ),
                "symbols": tuple(f"{item.reference}={item.symbol}" for item in self.observations),
                "common_anchor_pin_numbers": self.common_anchor_pin_numbers,
            },
        )


@dataclass(frozen=True, slots=True)
class ConnectorPeerMetadataOpenPartIdCandidate(Candidate):
    """Candidate whose display fields remain bound to native source rows."""

    source_evidence: ConnectorPeerMetadataOpenPartIdEvidence

    @classmethod
    def from_source_evidence(
        cls,
        source_evidence: ConnectorPeerMetadataOpenPartIdEvidence,
    ) -> ConnectorPeerMetadataOpenPartIdCandidate:
        projection = source_evidence.projection
        return cls(
            rule_id=projection.rule_id,
            subject=(
                f"{source_evidence.group.value} [{source_evidence.group.footprint}] "
                f"pin {source_evidence.pin_number}"
            ),
            message=_candidate_message(source_evidence.rule_id),
            evidence=projection.evidence,
            source_evidence=source_evidence,
        )

    def __post_init__(self) -> None:
        Candidate.__post_init__(self)
        projection = self.source_evidence.projection
        expected_subject = (
            f"{self.source_evidence.group.value} [{self.source_evidence.group.footprint}] "
            f"pin {self.source_evidence.pin_number}"
        )
        if (
            self.rule_id != projection.rule_id
            or self.subject != expected_subject
            or self.message != _candidate_message(self.source_evidence.rule_id)
            or self.evidence != projection.evidence
        ):
            raise ValueError(
                "Connector peer open-metadata finding must match its native source rows"
            )


def connector_footprint_peer_pin_metadata_open_part_id_outliers(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
) -> tuple[Candidate, ...]:
    """Review one metadata-divergent open pin among exact-part connector peers.

    Require a matching nonempty PART_ID, value, footprint, and complete pin
    inventory. Exactly one pin number may differ in function or electrical
    type. Some peers must assign that pin to one common exact net and another
    must leave it open. A separate meaningful pin with matching metadata and
    one common assignment anchors the comparison. These are review clues, not
    requirements to connect the open contact.
    """
    candidates: list[Candidate] = []
    groups = connector_footprint_peer_candidate_groups(
        observed,
        declared_references,
        include_part_id_peers=True,
    )
    for group in groups:
        eligible = _eligible_open_metadata_outlier(observed, group)
        if eligible is None or not eligible[3]:
            continue
        pin_number, observations, metadata_fields, anchors = eligible
        evidence = ConnectorPeerMetadataOpenPartIdEvidence(
            observed=observed,
            group=group,
            pin_number=pin_number,
            observations=observations,
            metadata_fields=metadata_fields,
            common_anchor_pin_numbers=anchors,
            declared_references=declared_references,
        )
        candidates.append(ConnectorPeerMetadataOpenPartIdCandidate.from_source_evidence(evidence))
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


def connector_footprint_peer_pin_metadata_open_part_id_without_anchor_outliers(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
) -> tuple[Candidate, ...]:
    """Review lower-confidence exact-part open-pin metadata differences.

    This opt-in candidate uses the same exact identity, complete inventory,
    single metadata mismatch, and assigned/open evidence as the anchored rule.
    It applies only when no separate meaningful pin provides a common-net
    anchor, so projects must explicitly enable it for review.
    """
    candidates: list[Candidate] = []
    groups = connector_footprint_peer_candidate_groups(
        observed,
        declared_references,
        include_part_id_peers=True,
    )
    for group in groups:
        eligible = _eligible_open_metadata_outlier(observed, group)
        if eligible is None:
            continue
        pin_number, observations, metadata_fields, anchors = eligible
        if anchors:
            continue
        evidence = ConnectorPeerMetadataOpenPartIdEvidence(
            observed=observed,
            group=group,
            pin_number=pin_number,
            observations=observations,
            metadata_fields=metadata_fields,
            common_anchor_pin_numbers=anchors,
            declared_references=declared_references,
            rule_id=UNANCHORED_RULE_ID,
        )
        candidates.append(ConnectorPeerMetadataOpenPartIdCandidate.from_source_evidence(evidence))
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


def _eligible_open_metadata_outlier(
    observed: NetlistContract,
    group: ConnectorFootprintPeerGroup,
) -> (
    tuple[
        str,
        tuple[ConnectorFootprintPeerPinFunctionObservation, ...],
        tuple[str, ...],
        tuple[str, ...],
    ]
    | None
):
    """Return the one source-supported mismatched open contact, if present."""
    if group.part_id is None or not group.part_id.strip():
        return None
    pin_rows: PeerPinFunctionRows | None = connector_footprint_peer_pin_function_rows(
        observed, group
    )
    if pin_rows is None:
        return None
    mismatches = tuple(
        (number, rows, _metadata_fields(rows))
        for number, rows in pin_rows
        if _metadata_fields(rows)
    )
    if len(mismatches) != 1:
        return None
    pin_number, target_rows, metadata_fields = mismatches[0]
    if not _has_one_assigned_net_and_an_open_peer(target_rows):
        return None
    anchors = tuple(
        sorted(
            (
                number
                for number, rows in pin_rows
                if number.casefold() != pin_number.casefold() and _is_common_meaningful_anchor(rows)
            ),
            key=lambda number: (number.casefold(), number),
        )
    )
    return pin_number, target_rows, metadata_fields, anchors


def _metadata_fields(
    rows: tuple[ConnectorFootprintPeerPinFunctionObservation, ...],
) -> tuple[str, ...]:
    """Name the native metadata fields that disagree across exact peers."""
    fields: list[str] = []
    if len({item.function.strip().casefold() for item in rows}) > 1:
        fields.append("function")
    if len({item.electrical_type.strip().casefold() for item in rows}) > 1:
        fields.append("electrical_type")
    return tuple(fields)


def _has_one_assigned_net_and_an_open_peer(
    rows: tuple[ConnectorFootprintPeerPinFunctionObservation, ...],
) -> bool:
    """Require both assigned and open peers, with no split or ambiguous nets."""
    if not rows or not any(not item.nets for item in rows):
        return False
    assigned = tuple(item for item in rows if item.nets)
    if not assigned or any(len(item.nets) != 1 or not item.nets[0].strip() for item in assigned):
        return False
    return len({item.nets[0] for item in assigned}) == 1


def _is_common_meaningful_anchor(
    rows: tuple[ConnectorFootprintPeerPinFunctionObservation, ...],
) -> bool:
    """Identify one consistently described, exact common-net anchor pin."""
    return (
        bool(rows)
        and not any(pin_function_is_generic(item.function) for item in rows)
        and len({item.function.strip().casefold() for item in rows}) == 1
        and len({item.electrical_type.strip().casefold() for item in rows}) == 1
        and all(len(item.nets) == 1 and item.nets[0].strip() for item in rows)
        and len({item.nets[0] for item in rows}) == 1
    )


def _candidate_message(rule_id: DesignLintRuleId) -> str:
    """Explain the review cue without inferring intended pin connectivity."""
    if rule_id == UNANCHORED_RULE_ID:
        return (
            "Fitted connector symbols with the same exact PART_ID, value, footprint, and complete "
            "pin inventory differ in native function or electrical-type metadata for this pin; "
            "some peers assign it to one common net while another leaves it open, without a "
            "separate common-net pin anchor. Review the approved pinout and intended contacts. "
            "These lower-confidence similarity clues do not establish that the open pin must be "
            "connected."
        )
    return (
        "Fitted connector symbols with the same exact PART_ID, value, footprint, and complete "
        "pin inventory differ in native function or electrical-type metadata for this pin; "
        "some peers assign it to one common net while another leaves it open, and a separate "
        "pin is consistently described and assigned. Review the approved pinout and intended "
        "contacts. These similarity and assignment clues do not establish that the open pin "
        "must be connected."
    )


def _validate_evidence(evidence: ConnectorPeerMetadataOpenPartIdEvidence) -> None:
    """Reject review evidence when its source group or native rows changed."""
    groups = connector_footprint_peer_candidate_groups(
        evidence.observed,
        evidence.declared_references,
        include_part_id_peers=True,
    )
    if evidence.group.part_id is None or evidence.group not in groups:
        raise ValueError("Connector open-metadata evidence requires a current exact PART_ID group")
    eligible = _eligible_open_metadata_outlier(evidence.observed, evidence.group)
    if eligible is None:
        raise ValueError("Connector open-metadata evidence requires one current open mismatch")
    pin_number, observations, metadata_fields, anchors = eligible
    if (evidence.rule_id == RULE_ID) != bool(anchors):
        raise ValueError("Connector open-metadata evidence has a changed anchor state")
    if (
        evidence.pin_number != pin_number
        or evidence.observations != observations
        or evidence.metadata_fields != metadata_fields
        or evidence.common_anchor_pin_numbers != anchors
    ):
        raise ValueError("Connector open-metadata evidence must match current native pin rows")
