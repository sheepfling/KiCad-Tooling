"""Source-bound settings rule reachability inputs for the design-lint catalog."""

from __future__ import annotations

from tests.design_lint_fixtures.catalog_reachability_pcb_drc_conflicting_netclass_definitions import (
    pcb_drc_conflicting_netclass_definitions_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_duplicate_board_section import (
    pcb_drc_duplicate_board_section_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_duplicate_net_settings_section import (
    pcb_drc_duplicate_net_settings_section_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_duplicate_severity import (
    pcb_drc_duplicate_severity_key_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_exact_netclass_scope import (
    pcb_drc_exact_netclass_scope_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_exact_reference_scope import (
    pcb_drc_exact_reference_scope_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_malformed_netclass_assignment import (
    pcb_drc_malformed_netclass_assignment_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_malformed_netclass_inventory import (
    pcb_drc_malformed_netclass_inventory_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_malformed_netclass_numeric_constraints import (
    pcb_drc_malformed_netclass_numeric_constraints_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_netclass_pattern_unmatched import (
    pcb_drc_netclass_pattern_unmatched_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_nonstring_severity_values import (
    pcb_drc_nonstring_severity_value_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_severity_keys import (
    pcb_drc_unknown_severity_key_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_severity_values import (
    pcb_drc_invalid_severity_value_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_drc_unresolved_netclass_assignment import (
    pcb_drc_unresolved_netclass_assignment_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_dru_contradictory_bounds import (
    pcb_dru_contradictory_bounds_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_dru_empty_disallow import (
    pcb_dru_empty_disallow_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_dru_malformed_bounds import (
    pcb_dru_malformed_bounds_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_dru_malformed_condition import (
    pcb_dru_malformed_condition_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_dru_unknown_constraint import (
    pcb_dru_unknown_constraint_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_dru_unknown_disallow_object import (
    pcb_dru_unknown_disallow_object_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_pcb_solder_mask_web import (
    pcb_solder_mask_web_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_power_connector_supply_coverage import (
    power_connector_supply_coverage_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_power_input_coverage import (
    power_input_coverage_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_power_output_coverage import (
    power_output_coverage_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_return_path_coverage import (
    return_path_configuration_rule_ids,
)
from tests.design_lint_fixtures.catalog_reachability_supply_range_configuration import (
    supply_range_configuration_rule_ids,
)
from tests.design_lint_fixtures.pcb_source_integrity import pcb_source_integrity_rule_ids
from tests.design_lint_fixtures.schematic_erc_duplicate_section import (
    schematic_erc_duplicate_section_rule_ids,
)
from tests.design_lint_fixtures.schematic_erc_duplicate_severity import (
    schematic_erc_duplicate_severity_rule_ids,
)
from tests.design_lint_fixtures.schematic_erc_global_severity import (
    schematic_erc_global_severity_rule_ids,
)
from tests.design_lint_fixtures.schematic_erc_nonstring_severity import (
    schematic_erc_nonstring_severity_rule_ids,
)
from tests.design_lint_fixtures.schematic_source_integrity import (
    schematic_source_integrity_rule_ids,
)


def source_bound_rule_ids() -> frozenset[str]:
    """Reach source-bound schematic and PCB review rules."""
    return (
        frozenset(
            {
                "bus.can_termination_contract_coverage",
                "connector.unreviewed_power_input_assignment",
                "connector.unreviewed_power_output_assignment",
                "connector.unreviewed_passive_supply_assignment",
                "connector.unreviewed_passive_return_assignment",
                "connector.unreviewed_passive_contact_assignment",
                "connector.unreviewed_active_contact_assignment",
                "pcb.via_pad_overlap_review",
                "pcb.required_board_only_hole_edge_clearance",
                "pcb.required_board_only_hole_copper_clearance",
            }
        )
        | schematic_erc_global_severity_rule_ids()
        | schematic_erc_duplicate_severity_rule_ids()
        | schematic_erc_duplicate_section_rule_ids()
        | schematic_erc_nonstring_severity_rule_ids()
        | schematic_source_integrity_rule_ids()
        | power_input_coverage_rule_ids()
        | power_output_coverage_rule_ids()
        | power_connector_supply_coverage_rule_ids()
        | return_path_configuration_rule_ids()
        | supply_range_configuration_rule_ids()
        | pcb_source_integrity_rule_ids()
        | pcb_drc_duplicate_severity_key_rule_ids()
        | pcb_drc_duplicate_board_section_rule_ids()
        | pcb_drc_duplicate_net_settings_section_rule_ids()
        | pcb_drc_conflicting_netclass_definitions_rule_ids()
        | pcb_drc_malformed_netclass_assignment_rule_ids()
        | pcb_drc_malformed_netclass_inventory_rule_ids()
        | pcb_drc_malformed_netclass_numeric_constraints_rule_ids()
        | pcb_drc_netclass_pattern_unmatched_rule_ids()
        | pcb_drc_exact_netclass_scope_rule_ids()
        | pcb_drc_exact_reference_scope_rule_ids()
        | pcb_dru_contradictory_bounds_rule_ids()
        | pcb_dru_malformed_bounds_rule_ids()
        | pcb_dru_malformed_condition_rule_ids()
        | pcb_dru_unknown_constraint_rule_ids()
        | pcb_dru_unknown_disallow_object_rule_ids()
        | pcb_dru_empty_disallow_rule_ids()
        | pcb_drc_unresolved_netclass_assignment_rule_ids()
        | pcb_drc_unknown_severity_key_rule_ids()
        | pcb_drc_invalid_severity_value_rule_ids()
        | pcb_drc_nonstring_severity_value_rule_ids()
        | pcb_solder_mask_web_rule_ids()
    )
