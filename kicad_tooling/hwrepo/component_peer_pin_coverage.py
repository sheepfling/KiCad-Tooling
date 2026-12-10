"""Source-bound applicability coverage for component peer pins."""

from __future__ import annotations

from .component_named_power_input_report_models import NAMED_POWER_INPUT_RULE_IDS
from .component_peer_pin_candidate_types import ComponentPeerPinFindingCounts
from .component_peer_pin_models import (
    POWER_INPUT_DIVERGENCE_RULE_IDS,
    UNCONNECTED_PEER_PIN_RULE_IDS,
    ComponentPeerPinRuleCoverage,
    ComponentPeerPinRuleId,
)
from .component_peer_pin_scan import ComponentPeerPinAssignmentScans, PeerPinAssignmentScan
from .component_peer_pin_types import GENERIC_COMPONENT_PEER_OPEN_RULE_IDS
from .design_lint_rule_mode_index import DesignLintRuleModeIndex


def component_peer_pin_rule_coverage(
    scans: ComponentPeerPinAssignmentScans,
    rule_modes: DesignLintRuleModeIndex,
    finding_counts: ComponentPeerPinFindingCounts,
    netlist_sha256: str,
) -> tuple[ComponentPeerPinRuleCoverage, ...]:
    """Bind component-peer pin applicability and findings to one native netlist."""
    rule_scans: tuple[tuple[ComponentPeerPinRuleId, PeerPinAssignmentScan], ...] = (
        ("component.peer_power_output_unconnected", scans.power_output),
        ("component.peer_signal_output_unconnected", scans.signal_output),
        ("component.peer_signal_input_unconnected", scans.signal_input),
        ("component.peer_bidirectional_pin_unconnected", scans.bidirectional),
        (
            "component.generic_peer_pin_assignment_outlier",
            scans.generic_assignment_outlier,
        ),
        (
            "component.peer_power_input_assignment_divergence",
            scans.power_input_assignment_divergence,
        ),
        (
            "component.peer_power_input_named_assignment_divergence",
            scans.named_power_input_assignment_divergence,
        ),
        (
            "component.peer_power_input_named_all_open",
            scans.named_power_input_all_open,
        ),
        (
            "component.peer_power_input_open_assignment",
            scans.power_input_open_assignment,
        ),
        ("component.generic_peer_pin_mixed_open", scans.generic_partial_open),
        ("component.generic_peer_pin_all_open", scans.generic_all_open),
    )
    result: list[ComponentPeerPinRuleCoverage] = []
    for rule_id, scan in rule_scans:
        peer_group_count = scan.exact_symbol_peer_group_count + scan.part_id_peer_group_count
        if peer_group_count == 0:
            status = (
                "INCOMPLETE_COMPONENT_IDENTITY"
                if scan.part_id_candidate_group_count > 0
                else "NO_COMPARABLE_PEERS"
            )
        elif scan.complete_pin_inventory_group_count == 0:
            status = "INCOMPLETE_PIN_INVENTORY"
        elif scan.matching_electrical_type_pin_group_count == 0:
            status = "NO_MATCHING_PIN_TYPES"
        elif scan.compatible_function_pin_group_count == 0:
            status = "NO_COMPATIBLE_PIN_FUNCTIONS"
        elif scan.unambiguous_assignment_pin_group_count == 0:
            status = "NO_UNAMBIGUOUS_ASSIGNMENTS"
        elif (
            rule_id in POWER_INPUT_DIVERGENCE_RULE_IDS
            and scan.open_assignment_pin_group_count == scan.unambiguous_assignment_pin_group_count
        ):
            status = "NO_COMPLETE_ASSIGNMENTS"
        elif (
            scan.incomplete_pin_inventory_group_count > 0
            or scan.part_id_incomplete_component_identity_group_count > 0
            or (
                rule_id in POWER_INPUT_DIVERGENCE_RULE_IDS
                and scan.open_assignment_pin_group_count > 0
            )
        ):
            status = "PARTIALLY_EVALUATED"
        else:
            status = "EVALUATED"
        finding_count = finding_counts.for_rule(rule_id)
        candidate_count = len(scan.outliers)
        result.append(
            ComponentPeerPinRuleCoverage(
                rule_id=rule_id,
                status=status,
                mode=rule_modes.mode_for(rule_id),
                netlist_sha256=netlist_sha256,
                exact_symbol_peer_group_count=scan.exact_symbol_peer_group_count,
                part_id_peer_group_count=scan.part_id_peer_group_count,
                part_id_candidate_group_count=scan.part_id_candidate_group_count,
                part_id_incomplete_component_identity_group_count=(
                    scan.part_id_incomplete_component_identity_group_count
                ),
                part_id_incomplete_component_identity_references=(
                    scan.part_id_incomplete_component_identity_references
                ),
                incomplete_pin_inventory_group_count=scan.incomplete_pin_inventory_group_count,
                incomplete_pin_inventory_references=scan.incomplete_pin_inventory_references,
                complete_pin_inventory_group_count=scan.complete_pin_inventory_group_count,
                comparable_pin_group_count=scan.comparable_pin_group_count,
                matching_electrical_type_pin_group_count=(
                    scan.matching_electrical_type_pin_group_count
                ),
                compatible_function_pin_group_count=scan.compatible_function_pin_group_count,
                ambiguous_assignment_pin_group_count=scan.ambiguous_assignment_pin_group_count,
                unambiguous_assignment_pin_group_count=(
                    scan.unambiguous_assignment_pin_group_count
                ),
                open_assignment_pin_group_count=scan.open_assignment_pin_group_count,
                candidate_group_count=candidate_count,
                deduplicated_candidate_group_count=scan.deduplicated_candidate_group_count,
                finding_count=finding_count,
                suppressed_candidate_count=candidate_count - finding_count,
                unconnected_pin_sources=(
                    finding_counts.unconnected_sources_for_rule(rule_id)
                    if rule_id in UNCONNECTED_PEER_PIN_RULE_IDS
                    else None
                ),
                power_input_assignment_divergence_sources=(
                    finding_counts.power_input_assignment_divergence_sources
                    if rule_id == "component.peer_power_input_assignment_divergence"
                    else None
                ),
                generic_peer_pin_assignment_outlier_sources=(
                    finding_counts.generic_peer_pin_assignment_outlier_sources
                    if rule_id == "component.generic_peer_pin_assignment_outlier"
                    else None
                ),
                named_power_input_sources=(
                    tuple(
                        source
                        for source in finding_counts.named_power_input_sources
                        if source.rule_id == rule_id
                    )
                    if rule_id in NAMED_POWER_INPUT_RULE_IDS
                    else None
                ),
                generic_peer_pin_open_sources=(
                    finding_counts.generic_peer_open_sources_for_rule(rule_id)
                    if rule_id in GENERIC_COMPONENT_PEER_OPEN_RULE_IDS
                    else None
                ),
            )
        )
    return tuple(result)
