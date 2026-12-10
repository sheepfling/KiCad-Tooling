"""Review all-open connector peer pins whose native role metadata is incomplete."""

from __future__ import annotations

from collections.abc import Mapping

from .connector_comparison_scope_types import ConnectorComparisonScopes
from .connector_footprint_peer_anchors import (
    connector_footprint_peer_common_anchor_pin_numbers,
)
from .connector_footprint_peer_groups import (
    complete_connector_footprint_peer_pin_inventory,
    connector_footprint_peer_candidate_groups,
    connector_footprint_peer_references_share_exact_symbol,
)
from .connector_footprint_peer_missing_metadata_open import (
    connector_peer_metadata_agrees_where_present,
)
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScanSource
from .connector_identity import native_pin_metadata_is_missing, partition_peer_assignments
from .design_lint_connector_footprint_peer_metadata_evidence import (
    ConnectorFootprintPeerMetadataCandidate,
    ConnectorFootprintPeerMetadataEvidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import (
    netlist_pin_function_index,
    netlist_pin_native_electrical_type_index,
    netlist_pin_net_index,
)

RULE_ID: DesignLintRuleId = "connector.footprint_peer_pin_missing_metadata_all_open"


def connector_footprint_peer_pin_missing_metadata_all_open(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
) -> tuple[Candidate, ...]:
    """Review an all-open peer contact when native role metadata is missing."""
    functions = netlist_pin_function_index(observed)
    electrical_types = netlist_pin_native_electrical_type_index(observed)
    pin_net_index = netlist_pin_net_index(observed)
    source = ConnectorFootprintPeerPinScanSource(
        observed=observed,
        declared_references=declared_references,
        peer_assignment_groups=peer_assignment_groups,
    )
    candidates: list[Candidate] = []

    groups = connector_footprint_peer_candidate_groups(
        observed,
        declared_references,
        include_part_id_peers=True,
        include_same_symbol_peers=True,
    )
    for group in groups:
        inventory = complete_connector_footprint_peer_pin_inventory(observed, group.references)
        if inventory is None:
            continue
        for pin_number in inventory.pin_numbers:
            assignments_by_pin = {
                f"{reference}.{inventory.displayed_numbers_by_reference[reference.casefold()][pin_number.casefold()]}": tuple(
                    sorted(
                        pin_net_index.get(
                            f"{reference}.{inventory.displayed_numbers_by_reference[reference.casefold()][pin_number.casefold()]}".casefold(),
                            frozenset(),
                        ),
                        key=lambda item: (item.casefold(), item),
                    )
                )
                for reference in group.references
            }
            for scope in partition_peer_assignments(
                assignments_by_pin,
                peer_assignment_groups,
            ):
                if len(scope.assignments_by_pin) < 2 or any(scope.assignments_by_pin.values()):
                    continue
                references = tuple(
                    sorted(
                        (pin.rpartition(".")[0] for pin in scope.assignments_by_pin),
                        key=lambda item: (item.casefold(), item),
                    )
                )
                if not _has_missing_metadata(
                    references,
                    pin_number,
                    inventory.displayed_numbers_by_reference,
                    functions,
                    electrical_types,
                ):
                    continue
                if not connector_peer_metadata_agrees_where_present(
                    references,
                    pin_number,
                    inventory.displayed_numbers_by_reference,
                    functions,
                    electrical_types,
                ):
                    continue

                anchors = connector_footprint_peer_common_anchor_pin_numbers(
                    inventory.pin_numbers,
                    pin_number,
                    references,
                    inventory.displayed_numbers_by_reference,
                    pin_net_index,
                )
                exact_symbol_peers = connector_footprint_peer_references_share_exact_symbol(
                    observed,
                    references,
                )
                exact_part_id_peers = group.part_id is not None
                if not anchors and not exact_symbol_peers and not exact_part_id_peers:
                    continue

                evidence = ConnectorFootprintPeerMetadataEvidence.from_scan(
                    source=source,
                    group=group,
                    scope=scope,
                    kind="missing_all_open",
                    pin_number=inventory.displayed_numbers_by_reference[
                        group.references[0].casefold()
                    ][pin_number.casefold()],
                    common_anchor_pin_numbers=anchors,
                )
                candidates.append(
                    ConnectorFootprintPeerMetadataCandidate.from_source_evidence(
                        evidence,
                        subject=f"{group.value} [{group.footprint}] pin {pin_number}",
                        message=(
                            "Fitted connector peers with matching value, footprint, and complete "
                            "pin inventory all leave this contact open, and at least one peer has "
                            "missing or unnamed native role metadata. "
                            + (
                                "The peer scope also has an exact common-net anchor. "
                                if anchors
                                else (
                                    "The peers share the same exact native symbol identity, "
                                    "with no common-net anchor. "
                                    if exact_symbol_peers
                                    else "The peers share the same exact PART_ID, "
                                    "with no common-net anchor. "
                                )
                            )
                            + "Review the exact pinouts and "
                            "project requirement; these clues do not establish a shared role or "
                            "require the contact to connect."
                            + (
                                " The comparison is scoped to a source-reviewed peer-assignment group."
                                if scope.peer_assignment_group is not None
                                else ""
                            )
                        ),
                    )
                )

    return tuple(
        sorted(
            candidates,
            key=lambda item: (
                item.subject.casefold(),
                tuple(item.evidence["assignments"]),
                tuple(item.evidence["missing_metadata"]),
            ),
        )
    )


def _has_missing_metadata(
    references: tuple[str, ...],
    pin_number: str,
    displayed_numbers: Mapping[str, Mapping[str, str]],
    functions: Mapping[str, str],
    electrical_types: Mapping[str, str],
) -> bool:
    for reference in references:
        pin_key = f"{reference}.{displayed_numbers[reference.casefold()][pin_number.casefold()]}".casefold()
        if native_pin_metadata_is_missing(functions.get(pin_key)) or native_pin_metadata_is_missing(
            electrical_types.get(pin_key)
        ):
            return True
    return False
