"""Format connector and peer-pin heuristic coverage evidence."""

from __future__ import annotations

from .design_lint_report_models import DesignLintReport


def connector_peer_report_lines(report: DesignLintReport) -> list[str]:
    """Render connector inventory and peer-pin coverage sections."""
    lines: list[str] = []
    if report.connector_coverage is not None:
        coverage = report.connector_coverage
        lines.append(f"Connector coverage: {coverage.status}")
        lines.append(f"  Scope: {coverage.scope}")
        if coverage.inventory_review_basis is not None:
            lines.append(f"  Inventory review basis: {coverage.inventory_review_basis}")
        if coverage.interface_catalog_path is not None:
            lines.append(
                "  Interface catalog: "
                f"{coverage.interface_catalog_path} "
                f"({coverage.interface_catalog_sha256 or 'unavailable'})"
            )
        for identifier in coverage.unbound_interface_ids:
            lines.append(f"  Unbound interface: {identifier}")
        for issue in coverage.catalog_issues:
            lines.append(f"  Catalog issue: {issue}")
        for entry in coverage.entries:
            lines.append(f"  {entry.status} connector {entry.reference}")
            if entry.interface_id is not None:
                lines.append(f"    Interface: {entry.interface_id}")
            if entry.basis:
                lines.append(f"    Basis: {entry.basis}")
            if entry.peer_assignment_group is not None:
                lines.append(f"    Peer-assignment group: {entry.peer_assignment_group}")
                lines.append(f"    Peer-assignment basis: {entry.peer_assignment_basis}")
            if entry.power_domain_comparison_group is not None:
                lines.append(f"    Power-domain group: {entry.power_domain_comparison_group}")
                lines.append(f"    Power-domain basis: {entry.power_domain_comparison_basis}")
                if entry.power_domain_group_members:
                    lines.append(
                        f"    Power-domain members: {', '.join(entry.power_domain_group_members)}"
                    )
                lines.append(
                    f"    Common domains: {entry.require_group_common_power_domains}; "
                    f"separate domains: {entry.require_separate_power_domains}; "
                    f"separate roles: {entry.require_group_separate_power_roles}"
                )
            if entry.return_comparison_group is not None:
                lines.append(f"    Return-comparison group: {entry.return_comparison_group}")
                lines.append(f"    Return-comparison basis: {entry.return_comparison_basis}")
            if entry.supply_comparison_group is not None:
                lines.append(f"    Supply-comparison group: {entry.supply_comparison_group}")
                lines.append(f"    Supply-comparison basis: {entry.supply_comparison_basis}")
            for pin in entry.mapped_pins:
                function = pin.symbol_function or "<unnamed>"
                nets = ", ".join(pin.nets) or "<unconnected>"
                lines.append(
                    f"    Interface pin {pin.interface_pin_number} ({pin.interface_signal}) "
                    f"maps to {pin.component_pin}: role={pin.role or '<unclassified>'}; "
                    f"symbol={function}; nets={nets}"
                )
            for pin, reason in entry.unlisted_pin_reasons.items():
                lines.append(f"    Reviewed unlisted pin {pin}: {reason}")
            for pin in entry.interface_pins_unmapped:
                lines.append(f"    Unmapped interface pin: {pin}")
            for pin in entry.interface_pins_unknown:
                lines.append(f"    Unknown interface pin: {pin}")
            unreviewed = {
                pin.component_pin.rsplit(".", 1)[-1]: pin
                for pin in entry.unreviewed_component_pin_evidence
            }
            for pin_number in entry.component_pins_unaccounted:
                evidence = unreviewed.get(pin_number)
                if evidence is None:
                    lines.append(f"    Unreviewed component pin: {pin_number}")
                    continue
                function = evidence.symbol_function or "<unnamed>"
                electrical_type = evidence.electrical_type or "<unknown>"
                nets = ", ".join(evidence.nets) or "<unconnected>"
                lines.append(
                    f"    Unreviewed component pin {evidence.component_pin}: "
                    f"function={function}; electrical_type={electrical_type}; nets={nets}"
                )
            for pin in entry.component_pins_unknown:
                lines.append(f"    Unknown component pin: {pin}")
            for issue in entry.issues:
                lines.append(f"    Issue: {issue}")

    peer_coverage = report.connector_peer_pin_coverage

    if peer_coverage is not None:
        lines.append(f"Connector peer-pin heuristic coverage: {peer_coverage.status}")
        lines.append(f"  Native netlist SHA-256: {peer_coverage.netlist_sha256}")
        lines.append(
            f"  Connector candidates: {peer_coverage.connector_candidate_count}; fitted: "
            f"{peer_coverage.fitted_connector_count}; exact-symbol peer groups: "
            f"{peer_coverage.exact_symbol_peer_group_count}"
        )
        lines.append(
            f"  Exact-symbol pin groups: {peer_coverage.exact_symbol_pin_group_count}; "
            f"unknown functions: "
            f"{peer_coverage.exact_symbol_pin_groups_with_unknown_function_count}; "
            f"common assignments: {peer_coverage.exact_symbol_pin_groups_with_common_assignment_count}; "
            f"different assignments: "
            f"{peer_coverage.exact_symbol_pin_groups_with_different_assignments_count}; "
            f"all unassigned: {peer_coverage.exact_symbol_pin_groups_all_unassigned_count}; "
            f"with an open assignment: "
            f"{peer_coverage.exact_symbol_pin_groups_with_open_assignment_count}"
        )
        part_id_coverage = peer_coverage.part_id_alias_coverage
        lines.append(
            f"  Cross-symbol PART_ID aliases: {part_id_coverage.status}; candidate/eligible "
            f"groups: {part_id_coverage.candidate_group_count}/"
            f"{part_id_coverage.eligible_peer_group_count}; compared pin groups: "
            f"{part_id_coverage.compared_pin_group_count}; incomplete identity/inventory/"
            f"metadata groups: {part_id_coverage.incomplete_component_identity_group_count}/"
            f"{part_id_coverage.incomplete_pin_inventory_group_count}/"
            f"{part_id_coverage.incomplete_pin_metadata_group_count}; differing metadata groups: "
            f"{part_id_coverage.differing_pin_metadata_group_count}; ambiguous assignments: "
            f"{part_id_coverage.ambiguous_assignment_pin_group_count}; outlier/divergence "
            f"findings: {part_id_coverage.outlier_finding_count}/"
            f"{part_id_coverage.divergence_finding_count}"
        )
        footprint_coverage = peer_coverage.footprint_alias_coverage
        lines.append(
            f"  PART_ID-free footprint aliases: {footprint_coverage.status}; candidate/eligible "
            f"groups: {footprint_coverage.candidate_group_count}/"
            f"{footprint_coverage.eligible_peer_group_count}; peer scopes: "
            f"{footprint_coverage.peer_scope_group_count}; evaluated/comparable pin groups: "
            f"{footprint_coverage.evaluated_pin_group_count}/"
            f"{footprint_coverage.compared_pin_group_count}; open/ambiguous assignments: "
            f"{footprint_coverage.unassigned_assignment_pin_group_count}/"
            f"{footprint_coverage.ambiguous_assignment_pin_group_count}; anchor/difference "
            f"groups: {footprint_coverage.common_anchor_group_count}/"
            f"{footprint_coverage.generic_different_assignment_pin_group_count}; findings: "
            f"{footprint_coverage.divergence_finding_count}; mixed-open peer groups: "
            f"{footprint_coverage.open_peer_pin_group_count}; unanchored/findings: "
            f"{footprint_coverage.unanchored_open_peer_pin_group_count}/"
            f"{footprint_coverage.open_outlier_finding_count}; all-open generic peer pins: "
            f"{footprint_coverage.all_open_finding_count} anchored candidates; "
            f"{footprint_coverage.unanchored_all_open_finding_count} unanchored candidates across "
            f"{footprint_coverage.unanchored_all_open_peer_pin_group_count} unanchored groups"
        )
        lines.append(
            "  Footprint-alias pin metadata groups: incomplete "
            f"{footprint_coverage.incomplete_pin_metadata_group_count}; differing "
            f"{footprint_coverage.differing_pin_metadata_group_count}; matching/eligible "
            f"{footprint_coverage.eligible_peer_group_count}"
        )
        lines.append(
            "  Named signal divergence groups/anchored findings/unanchored findings/unanchored groups: "
            f"{footprint_coverage.named_signal_different_assignment_pin_group_count}/"
            f"{footprint_coverage.named_signal_divergence_finding_count}/"
            f"{footprint_coverage.unanchored_named_signal_divergence_finding_count}/"
            f"{footprint_coverage.unanchored_named_signal_divergence_pin_group_count}"
        )
        lines.append(
            "  Named signal all-open groups/findings/unanchored findings: "
            f"{footprint_coverage.named_signal_all_open_peer_pin_group_count}/"
            f"{footprint_coverage.named_signal_all_open_finding_count}/"
            f"{footprint_coverage.unanchored_named_signal_all_open_finding_count}"
        )
        lines.append(
            "  Named passive divergence groups/findings/unanchored: "
            f"{footprint_coverage.named_passive_different_assignment_pin_group_count}/"
            f"{footprint_coverage.named_passive_divergence_finding_count}/"
            f"{footprint_coverage.unanchored_named_passive_divergence_pin_group_count}"
        )
        lines.append(
            f"  Repeated function groups: {peer_coverage.repeated_function_group_count}; "
            f"common assignments: "
            f"{peer_coverage.repeated_function_groups_with_common_assignment_count}; "
            f"different assignments: "
            f"{peer_coverage.repeated_function_groups_with_different_assignments_count}; "
            f"all unassigned: {peer_coverage.repeated_function_groups_all_unassigned_count}; "
            f"with an open assignment: "
            f"{peer_coverage.repeated_function_groups_with_open_assignment_count}"
        )
        lines.append(
            "  Review findings: repeated-function "
            f"{peer_coverage.repeated_function_finding_count}; peer outliers "
            f"{peer_coverage.peer_pin_outlier_finding_count}; peer divergences "
            f"{peer_coverage.peer_pin_divergence_finding_count}; all-open generic peer pins "
            f"{peer_coverage.generic_peer_pin_all_open_finding_count}; footprint-alias "
            f"divergences {footprint_coverage.divergence_finding_count}; footprint-alias "
            f"named signal divergences {footprint_coverage.named_signal_divergence_finding_count}; "
            f"named signal all-open anchored/unanchored "
            f"{footprint_coverage.named_signal_all_open_finding_count}/"
            f"{footprint_coverage.unanchored_named_signal_all_open_finding_count}; "
            f"named passive divergences anchored/unanchored "
            f"{footprint_coverage.named_passive_divergence_finding_count}/"
            f"{footprint_coverage.unanchored_named_passive_divergence_finding_count}; "
            f"footprint-alias "
            f"open outliers {footprint_coverage.open_outlier_finding_count}; all-open "
            f"anchored {footprint_coverage.all_open_finding_count}, unanchored "
            f"{footprint_coverage.unanchored_all_open_finding_count}"
        )
        lines.append(f"  Scope: {peer_coverage.scope}")
        for reference in peer_coverage.incomplete_pin_inventory_references:
            lines.append(f"  Incomplete exact-symbol pin inventory: {reference}")

    if report.component_peer_pin_coverage:
        lines.append("Component peer-pin assignment heuristic coverage:")
        for coverage in report.component_peer_pin_coverage:
            lines.append(
                f"  {coverage.rule_id}: {coverage.status} (mode: {coverage.mode}; "
                f"exact-symbol/PART_ID peer groups: "
                f"{coverage.exact_symbol_peer_group_count}/"
                f"{coverage.part_id_peer_group_count}; "
                f"PART_ID candidate/ineligible-identity groups: "
                f"{coverage.part_id_candidate_group_count}/"
                f"{coverage.part_id_incomplete_component_identity_group_count}; "
                f"complete/incomplete inventories: "
                f"{coverage.complete_pin_inventory_group_count}/"
                f"{coverage.incomplete_pin_inventory_group_count}; "
                f"comparable/type-matched/function-compatible pin groups: "
                f"{coverage.comparable_pin_group_count}/"
                f"{coverage.matching_electrical_type_pin_group_count}/"
                f"{coverage.compatible_function_pin_group_count}; "
                f"ambiguous/unambiguous assignments: "
                f"{coverage.ambiguous_assignment_pin_group_count}/"
                f"{coverage.unambiguous_assignment_pin_group_count}; "
                f"open assignments: {coverage.open_assignment_pin_group_count}; "
                f"candidates/deduplicated/findings/suppressed: "
                f"{coverage.candidate_group_count}/"
                f"{coverage.deduplicated_candidate_group_count}/"
                f"{coverage.finding_count}/{coverage.suppressed_candidate_count})"
            )
            lines.append(f"    Native netlist SHA-256: {coverage.netlist_sha256}")
            if coverage.part_id_incomplete_component_identity_references:
                references = ", ".join(coverage.part_id_incomplete_component_identity_references)
                lines.append(f"    PART_ID identity mismatch references: {references}")
            for reference in coverage.incomplete_pin_inventory_references:
                lines.append(f"    Incomplete peer inventory group includes: {reference}")
    return lines
