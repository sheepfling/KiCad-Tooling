"""The shipped lint catalog is tied to implementation and fault/control regressions."""

from __future__ import annotations

import hashlib
from importlib.resources import files
from typing import get_args

import pytest
from pydantic import ValidationError

from kicad_tooling.design_lint import catalog_text
from kicad_tooling.hwrepo.design_lint import (
    rule_catalog,
)
from kicad_tooling.hwrepo.design_lint_rule_models import (
    DesignLintRuleCatalog,
    DesignLintRuleCatalogDocument,
    DesignLintRuleMetadata,
)
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId

pytestmark = [pytest.mark.design_lint, pytest.mark.catalog_lint]


def test_catalog_ids_match_the_closed_policy_rule_type() -> None:
    catalog = rule_catalog()
    catalog_ids = tuple(item.rule_id for item in catalog.rules)
    assert sorted(catalog_ids) == sorted(get_args(DesignLintRuleId))
    assert len(catalog_ids) == len(set(catalog_ids))
    assert all(item.status == "active" for item in catalog.rules)
    assert all(
        item.default_mode == "off"
        for item in catalog.rules
        if item.rule_id
        in {
            "schematic.wire_end_on_pin_line",
            "schematic.pin_tip_on_wire_interior",
            "schematic.wire_endpoint_near_pin_tip",
            "schematic.label_near_wire_endpoint",
            "schematic.unmarked_wire_crossing",
            "schematic.unmarked_t_junction",
            "schematic.coincident_text_anchors",
            "schematic.free_text_overlap",
            "schematic.free_text_over_wire",
            "schematic.free_text_over_symbol_body",
            "schematic.wire_through_symbol_body",
            "pcb.board_only_footprint",
            "pcb.via_under_body",
            "connector.native_supply_return_share_net",
            "connector.cross_interface_equal_voltage_inputs",
            "connector.footprint_peer_pin_all_open",
            "connector.footprint_peer_pin_all_open_unanchored",
            "connector.footprint_peer_pin_unanchored_open_outlier",
            "connector.footprint_named_passive_assignment_divergence_unanchored",
            "connector.footprint_named_signal_assignment_divergence_unanchored",
            "connector.footprint_named_power_input_assignment_divergence_unanchored",
            "connector.footprint_named_power_output_assignment_divergence_unanchored",
            "connector.footprint_named_signal_open_outlier_unanchored",
            "connector.footprint_named_signal_all_open_unanchored",
            "connector.footprint_distinct_voltage_power_input_unanchored",
            "connector.footprint_same_voltage_power_input_unanchored",
            "connector.footprint_peer_pin_inventory_variance_part_id",
            "connector.footprint_peer_pin_metadata_open_part_id_without_anchor",
            "connector.generic_peer_pin_all_open",
            "connector.generic_peer_pin_all_open_unanchored",
            "connector.generic_peer_power_input_all_open",
            "connector.generic_peer_power_input_all_open_unanchored",
            "connector.generic_peer_power_input_open_outlier_unanchored",
            "connector.generic_peer_power_output_all_open",
            "connector.generic_peer_power_output_all_open_unanchored",
            "connector.generic_peer_power_output_open_outlier_unanchored",
            "component.generic_peer_pin_all_open",
            "component.generic_peer_pin_mixed_open",
            "component.generic_peer_pin_assignment_outlier",
            "component.repeated_signal_pin_assignment_divergence",
            "component.repeated_signal_pin_unassigned",
            "component.same_voltage_power_inputs_split",
            "component.mosfet_gate_without_visible_source_bias",
            "component.mosfet_gate_direct_drive",
            "component.mosfet_terminal_order_on_named_rails",
            "component.mosfet_drain_source_same_net",
            "component.mosfet_gate_source_same_net",
            "component.mosfet_gate_drain_same_net",
            "component.bjt_terminal_order_on_named_rails",
            "component.bjt_collector_emitter_same_net",
            "component.bjt_base_emitter_same_net",
            "component.bjt_base_collector_same_net",
            "component.bjt_base_without_visible_emitter_bias",
            "bus.serial_tx_rx_same_net",
            "bus.serial_tx_outputs_share_net",
            "bus.spi_chip_select_inputs_share_net",
            "bus.spi_data_outputs_share_net",
            "bus.spi_data_input_output_same_net",
            "bus.i2c_sda_scl_same_net",
            "bus.i3c_sda_scl_same_net",
            "bus.spi_clock_control_data_same_net",
            "bus.spi_clock_chip_select_same_net",
            "bus.can_tx_rx_same_net",
            "bus.can_tx_rx_label_mismatch",
            "bus.can_tx_outputs_share_net",
            "bus.usb_unconnected_data_pin",
            "bus.i2c_unconnected_pin",
            "bus.i3c_unconnected_pin",
            "bus.spi_unconnected_data_pin",
            "bus.spi_unconnected_clock_pin",
            "bus.serial_unconnected_pin",
            "bus.can_unconnected_direction_pin",
            "bus.rs485_unconnected_data_pin",
            "bus.ethernet_management_unconnected_pin",
            "bus.ethernet_data_unconnected_pin",
        }
    )
    assert all(
        item.default_mode == "review"
        for item in catalog.rules
        if item.rule_id
        not in {
            "connector.native_supply_return_share_net",
            "pcb.required_fitted_reference",
            "connector.cross_interface_equal_voltage_inputs",
            "schematic.named_single_pin_net",
            "schematic.net_label_typo",
            "schematic.mixed_label_scope",
            "schematic.hierarchical_label_mismatch",
            "schematic.duplicate_sheet_pin_name",
            "schematic.label_anchor_name_collision",
            "schematic.object_uuid_collision",
            "schematic.duplicate_no_connect",
            "schematic.duplicate_junction",
            "schematic.orphan_junction",
            "schematic.orphan_no_connect",
            "schematic.orphan_label",
            "component.two_pin_passive_island",
            "component.zero_ohm_rail_bridge",
            "component.low_resistance_rail_bridge",
            "component.low_resistance_ground_bridge",
            "component.zero_ohm_ground_bridge",
            "component.opposed_series_diodes",
            "component.antiparallel_diodes",
            "component.opposed_polarized_capacitors",
            "component.fuse_diode_bypass",
            "component.parallel_fuses",
            "component.fuse_low_resistance_bypass",
            "component.fuse_zero_ohm_bypass",
            "component.fuse_ground_bridge",
            "component.ferrite_ground_bridge",
            "component.inductor_ground_bridge",
            "component.diode_forward_rail_bridge",
            "component.series_element_rail_bridge",
            "component.capacitor_rail_bridge",
            "schematic.degenerate_segment",
            "schematic.no_connect_on_label",
            "schematic.no_connect_on_wire",
            "schematic.bus_entry_attachment_missing",
            "schematic.collinear_wire_overlap",
            "schematic.label_on_wire_interior",
            "schematic.sheet_pin_on_wire_interior",
            "schematic.sheet_pin_near_wire_endpoint",
            "schematic.conflicting_hierarchical_label_shapes",
            "schematic.hierarchical_label_shape_mismatch",
            "schematic.wire_end_on_pin_line",
            "schematic.pin_tip_on_wire_interior",
            "schematic.wire_endpoint_near_pin_tip",
            "schematic.label_near_wire_endpoint",
            "schematic.unmarked_wire_crossing",
            "schematic.unmarked_t_junction",
            "schematic.coincident_text_anchors",
            "schematic.free_text_overlap",
            "schematic.free_text_over_wire",
            "schematic.free_text_over_symbol_body",
            "schematic.wire_through_symbol_body",
            "pcb.board_only_footprint",
            "pcb.via_under_body",
            "connector.footprint_peer_pin_all_open",
            "connector.footprint_peer_pin_all_open_unanchored",
            "connector.footprint_peer_pin_unanchored_open_outlier",
            "connector.footprint_named_passive_assignment_divergence_unanchored",
            "connector.footprint_named_signal_assignment_divergence_unanchored",
            "connector.footprint_named_power_input_assignment_divergence_unanchored",
            "connector.footprint_named_power_output_assignment_divergence_unanchored",
            "connector.footprint_named_signal_open_outlier_unanchored",
            "connector.footprint_named_signal_all_open_unanchored",
            "connector.footprint_distinct_voltage_power_input_unanchored",
            "connector.footprint_same_voltage_power_input_unanchored",
            "connector.footprint_peer_pin_inventory_variance_part_id",
            "connector.footprint_peer_pin_metadata_open_part_id_without_anchor",
            "connector.generic_peer_pin_all_open",
            "connector.generic_peer_pin_all_open_unanchored",
            "connector.generic_peer_power_input_all_open",
            "connector.generic_peer_power_input_all_open_unanchored",
            "connector.generic_peer_power_input_open_outlier_unanchored",
            "connector.generic_peer_power_output_all_open",
            "connector.generic_peer_power_output_all_open_unanchored",
            "connector.generic_peer_power_output_open_outlier_unanchored",
            "component.generic_peer_pin_all_open",
            "component.generic_peer_pin_mixed_open",
            "component.generic_peer_pin_assignment_outlier",
            "component.repeated_signal_pin_assignment_divergence",
            "component.repeated_signal_pin_unassigned",
            "component.same_voltage_power_inputs_split",
            "component.mosfet_gate_without_visible_source_bias",
            "component.mosfet_gate_direct_drive",
            "component.mosfet_terminal_order_on_named_rails",
            "component.mosfet_drain_source_same_net",
            "component.mosfet_gate_source_same_net",
            "component.mosfet_gate_drain_same_net",
            "component.bjt_terminal_order_on_named_rails",
            "component.bjt_collector_emitter_same_net",
            "component.bjt_base_emitter_same_net",
            "component.bjt_base_collector_same_net",
            "component.bjt_base_without_visible_emitter_bias",
            "bus.serial_tx_rx_same_net",
            "bus.serial_tx_outputs_share_net",
            "bus.spi_chip_select_inputs_share_net",
            "bus.spi_data_outputs_share_net",
            "bus.spi_data_input_output_same_net",
            "bus.i2c_sda_scl_same_net",
            "bus.i3c_sda_scl_same_net",
            "bus.spi_clock_control_data_same_net",
            "bus.spi_clock_chip_select_same_net",
            "bus.can_tx_rx_same_net",
            "bus.can_tx_rx_label_mismatch",
            "bus.can_tx_outputs_share_net",
            "bus.usb_unconnected_data_pin",
            "bus.i2c_unconnected_pin",
            "bus.i3c_unconnected_pin",
            "bus.spi_unconnected_data_pin",
            "bus.spi_unconnected_clock_pin",
            "bus.serial_unconnected_pin",
            "bus.can_unconnected_direction_pin",
            "bus.rs485_unconnected_data_pin",
            "bus.ethernet_management_unconnected_pin",
            "bus.ethernet_data_unconnected_pin",
        }
    )
    assert all(item.maturity == "synthetic_validated" for item in catalog.rules)


def test_connector_return_and_named_power_open_prompts_default_to_review() -> None:
    modes = {item.rule_id: item.default_mode for item in rule_catalog().rules}

    assert modes["connector.footprint_named_return_assignment_divergence"] == "review"
    assert modes["connector.footprint_named_power_input_open_outlier_unanchored"] == "review"
    assert modes["connector.return_domains_across_interfaces"] == "review"


def test_default_block_requires_project_authored_population_evidence() -> None:
    catalog = rule_catalog()
    blocking_rules = {item.rule_id: item for item in catalog.rules if item.default_mode == "block"}

    assert set(blocking_rules) == {"pcb.required_fitted_reference"}
    requirement = blocking_rules["pcb.required_fitted_reference"]
    assert "project-authored required fitted-reference map" in requirement.predicate
    assert "do not infer requirements from similar components" in requirement.predicate
    assert requirement.fault_fixtures
    assert requirement.valid_control_fixtures
    assert requirement.maturity == "synthetic_validated"


def test_catalog_digest_binds_the_shipped_metadata_bytes() -> None:
    content = files("kicad_tooling.hwrepo").joinpath("design-lint-rules.json").read_bytes()
    assert rule_catalog().sha256 == hashlib.sha256(content).hexdigest()
    assert rule_catalog().schema_version == "3"
    assert {item.theme for item in rule_catalog().rules} <= {
        "connectors",
        "interfaces",
        "components",
        "power",
        "returns",
        "schematic",
        "pcb",
    }


def test_current_catalog_requires_an_explicit_theme_for_every_rule() -> None:
    catalog = rule_catalog()
    assert all(item.theme != "legacy" for item in catalog.rules)
    assert all(item.implementation_owner != "legacy" for item in catalog.rules)
    assert all(item.implementation_owner in item.implementation_refs for item in catalog.rules)

    rule_documents = tuple(item.model_dump(mode="python") for item in catalog.rules)
    document = {"schema_version": "3", "rules": rule_documents}
    rule_documents[0].pop("theme")
    with pytest.raises(ValidationError, match="must declare their theme"):
        DesignLintRuleCatalogDocument.model_validate(document)

    rule_documents[0]["theme"] = catalog.rules[0].theme
    rule_documents[0].pop("implementation_owner")
    with pytest.raises(ValidationError, match="must declare an implementation owner"):
        DesignLintRuleCatalogDocument.model_validate(document)

    invalid_owner = catalog.rules[0].model_dump(mode="python")
    invalid_owner["implementation_owner"] = "kicad_tooling/hwrepo/missing.py#missing_check"
    with pytest.raises(ValidationError, match="must be listed in implementation_refs"):
        DesignLintRuleMetadata.model_validate(invalid_owner)


def test_standalone_catalog_text_includes_default_and_evidence_limits() -> None:
    catalog = rule_catalog()
    rendered = catalog_text(catalog)
    assert f"{len(catalog.rules)} active rules" in rendered
    assert catalog.sha256 in rendered
    assert "connector.repeated_pin_function" in rendered
    assert "theme connectors" in rendered
    assert (
        "Owner: kicad_tooling/hwrepo/connector_identity.py#similar_connector_pin_groups" in rendered
    )
    assert "default review" in rendered
    assert "Evidence:" in rendered
    assert "Limits:" in rendered


def test_catalog_metadata_filters_preserve_source_identity() -> None:
    complete = rule_catalog()
    chosen = next(item for item in complete.rules if item.rule_id == "bus.usb_c_sbu_same_net")
    selected = rule_catalog(
        theme="interfaces",
        status=chosen.status,
        maturity=chosen.maturity,
        default_mode=chosen.default_mode,
        rule_id=chosen.rule_id,
    )
    assert selected.rules == (chosen,)
    assert selected.sha256 == complete.sha256
    assert rule_catalog(theme="pcb", rule_id=chosen.rule_id).rules == ()
    spi = rule_catalog(theme="interfaces", rule_id_prefix="bus.spi_")
    assert spi.rules
    assert all(item.rule_id.startswith("bus.spi_") for item in spi.rules)


def test_legacy_catalog_report_defaults_new_metamorphic_fields_to_unreviewed() -> None:
    metadata = rule_catalog().rules[0].model_dump(mode="python")
    metadata.pop("theme")
    metadata.pop("implementation_owner")
    metadata.pop("metamorphic_fixtures")
    metadata.pop("metamorphic_status")
    metadata.pop("metamorphic_not_applicable_basis")
    legacy_rule = DesignLintRuleMetadata.model_validate(metadata)
    assert legacy_rule.theme == "legacy"
    assert legacy_rule.implementation_owner == "legacy"
    assert legacy_rule.metamorphic_status == "unreviewed"
    legacy_catalog = DesignLintRuleCatalog(
        schema_version="1",
        sha256="a" * 64,
        rules=(legacy_rule,),
    )
    assert legacy_catalog.schema_version == "1"
