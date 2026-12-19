"""Review open connector peer pins when native role metadata is incomplete."""

from __future__ import annotations

from collections.abc import Mapping

from .casefold_mapping_lookup import casefolded_unique_index
from .connector_comparison_scope_types import ConnectorComparisonScopes
from .connector_footprint_peer_anchors import (
    connector_footprint_peer_common_anchor_pin_numbers,
)
from .connector_footprint_peer_groups import (
    complete_connector_footprint_peer_pin_inventory,
    connector_footprint_peer_candidate_groups,
)
from .connector_footprint_peer_pin_types import ConnectorFootprintPeerPinScanSource
from .connector_identity import native_pin_metadata_is_missing, partition_peer_assignments
from .design_lint_connector_footprint_peer_metadata_evidence import (
    ConnectorFootprintPeerMetadataCandidate,
    ConnectorFootprintPeerMetadataEvidence,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .native_pin_evidence import reliable_native_pin_assignments, unreliable_assigned_native_pins
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import connected_pin_net_index

RULE_ID: DesignLintRuleId = "connector.footprint_peer_pin_missing_metadata_open_outlier"


def connector_footprint_peer_pin_missing_metadata_open_outliers(
    observed: NetlistContract,
    declared_references: tuple[str, ...] = (),
    peer_assignment_groups: ConnectorComparisonScopes | None = None,
) -> tuple[Candidate, ...]:
    """Review a partially open peer pin when exact assignments and an anchor agree."""
    functions = casefolded_unique_index(observed.pin_functions)
    electrical_types = casefolded_unique_index(observed.pin_electrical_types)
    ambiguous = ({pin.casefold() for pin in observed.pin_functions} - functions.keys()) | (
        {pin.casefold() for pin in observed.pin_electrical_types} - electrical_types.keys()
    )
    source = ConnectorFootprintPeerPinScanSource(
        observed=observed,
        declared_references=declared_references,
        peer_assignment_groups=peer_assignment_groups,
    )
    pin_nets = connected_pin_net_index(observed)
    reliable_nets = reliable_native_pin_assignments(observed)
    unreliable_pins = unreliable_assigned_native_pins(observed)

    candidates: list[Candidate] = []
    groups = connector_footprint_peer_candidate_groups(
        observed,
        declared_references,
        include_part_id_peers=True,
    )
    for group in groups:
        inventory = complete_connector_footprint_peer_pin_inventory(observed, group.references)
        if inventory is None:
            continue
        pin_numbers = inventory.pin_numbers
        displayed_numbers = inventory.displayed_numbers_by_reference

        for pin_number in pin_numbers:
            assignments_by_pin: dict[str, tuple[str, ...]] = {}
            missing_by_reference: dict[str, tuple[str, ...]] = {}
            for reference in group.references:
                reference_key = reference.casefold()
                display_pin = displayed_numbers[reference_key][pin_number.casefold()]
                pin = f"{reference}.{display_pin}"
                if pin.casefold() in ambiguous:
                    break
                function = functions.get(pin.casefold())
                electrical_type = electrical_types.get(pin.casefold())
                missing_fields = tuple(
                    field
                    for field, value in (
                        ("pin_function", function),
                        ("pin_electrical_type", electrical_type),
                    )
                    if native_pin_metadata_is_missing(value)
                )
                if missing_fields:
                    missing_by_reference[reference_key] = missing_fields
                assignments_by_pin[pin] = tuple(
                    sorted(
                        pin_nets.get(pin.casefold(), ()), key=lambda item: (item.casefold(), item)
                    )
                )

            if len(assignments_by_pin) != len(group.references) or not missing_by_reference:
                continue

            for partition in partition_peer_assignments(
                assignments_by_pin,
                peer_assignment_groups,
            ):
                if any(pin.casefold() in unreliable_pins for pin in partition.assignments_by_pin):
                    continue
                peer_group = partition.peer_assignment_group
                scoped_assignments = partition.assignments_by_pin
                if len(scoped_assignments) < 2:
                    continue
                scope_references = tuple(
                    sorted(
                        (pin.rsplit(".", 1)[0] for pin in scoped_assignments),
                        key=lambda item: (item.casefold(), item),
                    )
                )
                if not any(
                    reference.casefold() in missing_by_reference for reference in scope_references
                ):
                    continue

                assignment_values = tuple(scoped_assignments.values())
                assigned_values = tuple(nets for nets in assignment_values if nets)
                if (
                    not assigned_values
                    or len(assigned_values) == len(assignment_values)
                    or any(len(nets) != 1 for nets in assigned_values)
                    or len({nets[0] for nets in assigned_values}) != 1
                ):
                    continue

                if not _metadata_agrees_where_present(
                    scope_references,
                    pin_number,
                    displayed_numbers,
                    functions,
                    electrical_types,
                ):
                    continue

                anchors = connector_footprint_peer_common_anchor_pin_numbers(
                    pin_numbers,
                    pin_number,
                    scope_references,
                    displayed_numbers,
                    reliable_nets,
                )
                if not anchors:
                    continue

                displayed_target = displayed_numbers[group.references[0].casefold()][
                    pin_number.casefold()
                ]
                typed_source = ConnectorFootprintPeerMetadataEvidence.from_scan(
                    source=source,
                    group=group,
                    scope=partition,
                    kind="missing_open",
                    pin_number=displayed_target,
                    common_anchor_pin_numbers=anchors,
                )
                candidates.append(
                    ConnectorFootprintPeerMetadataCandidate.from_source_evidence(
                        typed_source,
                        subject=f"{group.value} [{group.footprint}] pin {displayed_target}",
                        message=(
                            "Fitted connector aliases with matching value, footprint, and complete "
                            "pin inventory have missing or unnamed native role metadata for this "
                            "pin. It is assigned to one exact net on some peers and unassigned on "
                            "others, while another pin has one exact common net. Review the exact "
                            "symbol pinouts and project requirement; these clues do not establish "
                            "a shared role or require the open pin to connect."
                            + (
                                " The comparison is scoped to a source-reviewed peer-assignment group."
                                if peer_group is not None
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


def _metadata_agrees_where_present(
    references: tuple[str, ...],
    pin_number: str,
    displayed_numbers: Mapping[str, Mapping[str, str]],
    functions: Mapping[str, str],
    electrical_types: Mapping[str, str],
) -> bool:
    """Reject scopes whose available metadata already shows different pin roles."""
    for metadata in (functions, electrical_types):
        values: set[str] = set()
        for reference in references:
            value = metadata.get(
                f"{reference}.{displayed_numbers[reference.casefold()][pin_number.casefold()]}".casefold()
            )
            if value is not None and not native_pin_metadata_is_missing(value):
                values.add(value.strip().casefold())
        if len(values) > 1:
            return False
    return True
