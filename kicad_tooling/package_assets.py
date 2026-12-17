"""Required runtime and CI assets plus package-payload checks for wheels."""

from __future__ import annotations

import zipfile
from email.parser import Parser
from pathlib import Path, PurePosixPath

REQUIRED_WHEEL_ASSETS = frozenset(
    {
        "kicad_tooling/tool-surfaces.json",
        "kicad_tooling/py.typed",
        "kicad_tooling/package_assets.py",
        "kicad_tooling/package_build.py",
        "kicad_tooling/pytest_scope.py",
        "kicad_tooling/hwrepo/external_protection_models.py",
        "kicad_tooling/hwrepo/component_bjt_base_drive.py",
        "kicad_tooling/hwrepo/component_bjt_base_bias.py",
        "kicad_tooling/hwrepo/component_bjt_symbols.py",
        "kicad_tooling/hwrepo/component_mosfet_symbols.py",
        "kicad_tooling/hwrepo/design_lint_component_mosfet_terminals.py",
        "kicad_tooling/hwrepo/design_lint_component_power_input_open_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_gpio_control_voltage_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_connector_return_signal_net_candidate_evidence.py",
        "kicad_tooling/hwrepo/connector_return_signal_roles.py",
        "kicad_tooling/hwrepo/design_lint_connector_footprint_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_return_candidate_evidence.py",
        "kicad_tooling/hwrepo/component_pin_types.py",
        "kicad_tooling/hwrepo/component_role_models.py",
        "kicad_tooling/hwrepo/power_path_models.py",
        "kicad_tooling/hwrepo/power_sequence_models.py",
        "kicad_tooling/hwrepo/power_connectivity_models.py",
        "kicad_tooling/hwrepo/ic_decoupling_models.py",
        "kicad_tooling/hwrepo/analysis_state_models.py",
        "kicad_tooling/hwrepo/crystal_network_models.py",
        "kicad_tooling/hwrepo/pcb_keepout_models.py",
        "kicad_tooling/hwrepo/usb_c_models.py",
        "kicad_tooling/hwrepo/spi_clock_data_same_net.py",
        "kicad_tooling/hwrepo/two_pin_leds.py",
        "kicad_tooling/hwrepo/spi_control_same_net.py",
        "kicad_tooling/hwrepo/spi_role_assignments.py",
        "kicad_tooling/ci_hosted_spi_clock_control_same_net.py",
        "kicad_tooling/hwrepo/can_tx_rx_same_net.py",
        "kicad_tooling/ci_hosted_can_tx_rx_same_net.py",
        "kicad_tooling/hwrepo/usb_data_same_net.py",
        "kicad_tooling/ci_hosted_usb_data_same_net.py",
        "kicad_tooling/hwrepo/usb_c_cc_same_net.py",
        "kicad_tooling/hwrepo/usb_c_cc_controller_same_net.py",
        "kicad_tooling/hwrepo/usb_c_cc_endpoint_pairing.py",
        "kicad_tooling/hwrepo/design_lint_usb_c_cc_endpoint_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_usb_c_cc_named_rail_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_usb_c_superspeed_lane_candidate_evidence.py",
        "kicad_tooling/hwrepo/serial_endpoint_role_collision.py",
        "kicad_tooling/hwrepo/design_lint_serial_peer_candidate_evidence.py",
        "kicad_tooling/hwrepo/design_lint_usb_peer_candidate_evidence.py",
        "kicad_tooling/hwrepo/mcp_workflow_design_lint.py",
        "kicad_tooling/hwrepo/design_lint_usb_c_same_net_candidates.py",
        "kicad_tooling/ci_hosted_usb_c_cc_same_net.py",
        "kicad_tooling/ci_hosted_usb_c_cc_controller_same_net.py",
        "kicad_tooling/ci_hosted_usb_c_cc_endpoint_crossed.py",
        "kicad_tooling/hwrepo/netlist_pin_assignments.py",
        "kicad_tooling/hwrepo/rs485_ab_same_net.py",
        "kicad_tooling/ci_hosted_rs485_ab_same_net.py",
        "kicad_tooling/hwrepo/design_lint_rs485_unconnected_pair_candidate_evidence.py",
        "kicad_tooling/ci_hosted_kicad10_images.py",
        "kicad_tooling/hwrepo/can_signal_functions.py",
        "kicad_tooling/hwrepo/can_tx_output_sharing.py",
        "kicad_tooling/hwrepo/component_references.py",
        "kicad_tooling/hwrepo/signal_pair_tx_output_sharing.py",
        "kicad_tooling/ci_hosted_can_tx_output_sharing.py",
        "kicad_tooling/hwrepo/usb_data_path_models.py",
        "kicad_tooling/hwrepo/usb_data_path_component_models.py",
        "kicad_tooling/hwrepo/connector_return_distribution_models.py",
        "kicad_tooling/hwrepo/connector_mapped_signal_sharing.py",
        "kicad_tooling/hwrepo/connector_mapped_supply_comparison.py",
        "kicad_tooling/hwrepo/connector_mapped_power_return_sharing.py",
        "kicad_tooling/hwrepo/design_lint_connector_mapped_power_return_evidence.py",
        "kicad_tooling/hwrepo/connector_mapped_cross_supply_domains.py",
        "kicad_tooling/hwrepo/design_lint_connector_mapped_cross_supply_evidence.py",
        "kicad_tooling/hwrepo/connector_mapped_cross_return_domains.py",
        "kicad_tooling/hwrepo/design_lint_connector_mapped_cross_return_evidence.py",
        "kicad_tooling/hwrepo/connector_mapped_return_split_nets.py",
        "kicad_tooling/hwrepo/connector_mapped_role_contacts.py",
        "kicad_tooling/hwrepo/design_lint_connector_mapped_role_split_evidence.py",
        "kicad_tooling/hwrepo/connector_mapped_supply_split_nets.py",
        "kicad_tooling/hwrepo/design_lint_connector_mapped_supply_split_evidence.py",
        "kicad_tooling/hwrepo/connector_mapped_signal_split_nets.py",
        "kicad_tooling/hwrepo/pcb_silkscreen_text_thickness_minimum_models.py",
        "kicad_tooling/hwrepo/pcb_silkscreen_text_thickness_minimum_review.py",
        "kicad_tooling/hwrepo/pcb_hole_to_hole_clearance_minimum_models.py",
        "kicad_tooling/hwrepo/pcb_hole_to_hole_clearance_minimum_review.py",
        "kicad_tooling/hwrepo/design_lint_pcb_rule_collection.py",
        "kicad_tooling/hwrepo/pcb_creepage_rule_models.py",
        "kicad_tooling/hwrepo/pcb_creepage_rule_review.py",
        "kicad_tooling/hwrepo/design_lint_pcb_creepage_evidence.py",
        "kicad_tooling/hwrepo/pcb_physical_hole_rule_models.py",
        "kicad_tooling/hwrepo/pcb_physical_hole_rule_review.py",
        "kicad_tooling/hwrepo/design_lint_pcb_physical_hole_evidence.py",
        "kicad_tooling/hwrepo/pcb_physical_clearance_rule_models.py",
        "kicad_tooling/hwrepo/pcb_physical_clearance_rule_review.py",
        "kicad_tooling/hwrepo/design_lint_pcb_physical_clearance_evidence.py",
        "kicad_tooling/hwrepo/pcb_silkscreen_clearance_minimum_models.py",
        "kicad_tooling/hwrepo/pcb_silkscreen_clearance_minimum_review.py",
        "kicad_tooling/hwrepo/design_lint_pcb_silkscreen_clearance_evidence.py",
        "kicad_tooling/markdown_check/__main__.py",
        "kicad_tooling/fixtures/foreign-eagle-board.xml",
        "kicad_tooling/fixtures/scaffold-license.txt",
        "kicad_tooling/hwrepo/design-lint-rules.json",
        "kicad_tooling/hwrepo/pcb_variant_probe.py.in",
        "kicad_tooling/hwrepo/native_pcb_probe_touch_clearance.py.in",
        "kicad_tooling/hwrepo/schematic-text-metrics.json",
        "kicad_tooling/hwrepo/assets/three_d_viewer.js",
        "kicad_tooling/hwrepo/assets/threejs-LICENSE.txt",
        "kicad_tooling/hwrepo/fixtures/pcb-return-alternate-layer-via.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-alternate-layer-open.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-zone-connected.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-zone-split.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-zone-through-hole-split.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-unstitched-planes.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-stitched-planes.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-net-tie-connected.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-net-tie-dnp.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-isolation-open.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-isolation-bridged.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-four-port-db9-return-control.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-four-port-db9-connector-island.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-return-four-port-db9-single-open.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-access-probe-envelope.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-decoupling-placement.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-protection-entry-path.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-switching-loop.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-switching-loop-inner-plane.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-switching-loop-split-plane.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-reference-narrow-void-control.kicad_pcb",
        "kicad_tooling/hwrepo/fixtures/pcb-reference-narrow-void-fault.kicad_pcb",
        "kicad_tooling/hwrepo/kicad_library_license.txt",
        "kicad_tooling/hwrepo/design_lint_usb_c_vbus_candidate_evidence.py",
    }
)


def wheel_contents(wheel: Path) -> tuple[str, dict[str, bytes]]:
    """Read authoritative metadata and required package payload from a wheel."""
    with zipfile.ZipFile(wheel) as archive:
        metadata_names = [
            name
            for name in archive.namelist()
            if len(PurePosixPath(name).parts) >= 2
            and PurePosixPath(name).parts[-2].endswith(".dist-info")
            and PurePosixPath(name).parts[-1] == "METADATA"
        ]
        if len(metadata_names) != 1:
            raise ValueError(f"Expected one distribution metadata file in {wheel}")
        metadata_name = metadata_names[0]
        metadata = Parser().parsestr(archive.read(metadata_name).decode("utf-8"))
        version = metadata["Version"]
        if metadata["Name"] != "kicad-team-tooling" or not version:
            raise ValueError(f"Unexpected distribution metadata in {wheel}")
        payload = {
            name: archive.read(name)
            for name in archive.namelist()
            if PurePosixPath(name).parts[:1] == ("kicad_tooling",) or name == metadata_name
        }
        missing = REQUIRED_WHEEL_ASSETS - payload.keys()
        if missing:
            raise ValueError(f"Missing package assets in {wheel}: {missing}")
        return version, payload
