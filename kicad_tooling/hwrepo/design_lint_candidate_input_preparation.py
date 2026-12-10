"""Assemble theme-owned evidence into the shared candidate-scanner contract."""

from __future__ import annotations

from .bus_signal_pairs import ComplementaryPinFunctionAliasResolution
from .design_lint_bus_inputs import BusCandidateInputs
from .design_lint_candidate_inputs import (
    ComponentCandidateInputs,
    ConnectorCandidateInputs,
    DesignLintCandidateInputs,
    MappedCandidateInputs,
)
from .design_lint_connector_no_connect_evidence import (
    source_bound_schematic_no_connect_markers,
)
from .design_lint_control_inputs import ControlCandidateInputs
from .design_lint_evaluation_types import DesignLintEvaluationRequest
from .design_lint_pcb_inputs import PcbCandidateInputs
from .design_lint_peer_evaluation import PeerDesignLintEvidence
from .design_lint_peer_inputs import PeerCandidateInputs
from .design_lint_power_inputs import PowerCandidateInputs
from .design_lint_report_status_evidence import DesignLintResolvedCoverage
from .design_lint_rule_mode_index import DesignLintRuleModeIndex
from .design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from .i2c_address_inputs import I2cAddressCandidateInput
from .i2c_pullup_inputs import I2cPullupSnifferInput
from .netlist_contract_models import NetlistContract


def prepare_candidate_inputs(
    request: DesignLintEvaluationRequest,
    observed: NetlistContract,
    coverage: DesignLintResolvedCoverage,
    pcb_inputs: PcbCandidateInputs,
    peer_evidence: PeerDesignLintEvidence,
    complementary_alias_resolution: ComplementaryPinFunctionAliasResolution,
    rule_modes: DesignLintRuleModeIndex,
) -> DesignLintCandidateInputs:
    """Route resolved theme records into the stable candidate-scanner handoff."""
    coach = request.coach
    policy = request.policy
    connector_power_output_mode = rule_modes.mode_for("connector.unconnected_power_output")
    peer_power_output_mode = rule_modes.mode_for("component.peer_power_output_unconnected")
    return DesignLintCandidateInputs(
        observed=observed,
        netlist_sha256=coach.netlist_sha256,
        electrical_contract_source_identity=request.electrical_contract_source_identity,
        catalog=rule_modes.catalog,
        schematic_geometry=request.schematic_geometry,
        stm32_pin_map_coverage=coverage.stm32_pin_map,
        reviewed_connector_references=peer_evidence.reviewed_connector_references,
        connector=ConnectorCandidateInputs(
            coverage=request.component_map_coverage.connector_coverage,
            return_distribution=coverage.connector_return_distribution,
            stateful_contact_map=policy.connector_stateful_contact_map,
            power_output_review_enabled=connector_power_output_mode != "off",
            schematic_no_connect_markers=source_bound_schematic_no_connect_markers(
                request.schematic_geometry,
                coverage.geometry,
            ),
        ),
        component=ComponentCandidateInputs(
            peer_pin_assignment_scans=peer_evidence.peer_pin_assignment_scans,
            peer_power_output_review_enabled=peer_power_output_mode != "off",
        ),
        control=ControlCandidateInputs.from_legacy_arguments(
            observed,
            coverage.control_input_bias,
            netlist_sha256=coach.netlist_sha256,
            electrical_contract_source_identity=request.electrical_contract_source_identity,
        ),
        power=PowerCandidateInputs(
            component_role_map=policy.component_role_map,
            power_path_map=policy.power_path_map,
            power_sequence_map=policy.power_sequence_map,
            oscillator_output_path_map=policy.oscillator_output_path_map,
            ic_decoupling_map=policy.ic_decoupling_map,
            regulator_passive_topology_map=policy.regulator_passive_topology_map,
            led_current_map=policy.led_current_map,
        ),
        bus=BusCandidateInputs(
            observed=observed,
            i2c_address=I2cAddressCandidateInput.from_candidate_arguments(
                observed, policy.i2c_address_map, coverage.i2c_address
            ),
            i2c_pullup=I2cPullupSnifferInput.from_legacy_arguments(
                observed,
                coverage.i2c_pullup_heuristic,
                electrical_contract_source_identity=request.electrical_contract_source_identity,
            ),
            complementary_alias_resolution=complementary_alias_resolution,
            i2c_peer_reference_scan=peer_evidence.i2c_peer_reference_scan,
            spi_roster=request.spi_roster,
            spi_peer_reference_scan=peer_evidence.spi_peer_reference_scan,
            can_peer_reference_scan=peer_evidence.can_peer_reference_scan,
            rs485_peer_reference_scan=peer_evidence.rs485_peer_reference_scan,
            pcb_differential_pair_rule_map=policy.pcb_differential_pair_rule_map,
            reviewed_connector_references=peer_evidence.reviewed_connector_references,
            netlist_sha256=coach.netlist_sha256,
        ),
        peer=PeerCandidateInputs(
            digital_voltage_context=request.peer_scan_inputs.digital_peer_voltage_context,
            digital_voltage_scan=peer_evidence.digital_peer_voltage_scan,
            usb_reference_scan=peer_evidence.usb_peer_reference_scan,
            serial_reference_scan=peer_evidence.serial_peer_reference_scan,
            serial_roster=request.peer_scan_inputs.serial_peer_roster,
            usb_c_port_roster=request.usb_c_port_roster,
            netlist_sha256=coach.netlist_sha256,
        ),
        mapped=MappedCandidateInputs(
            external_protection=coverage.external_protection,
            crystal_network=coverage.crystal_network,
            regulator_feedback=coverage.regulator_feedback,
            signal_divider=coverage.signal_divider,
            rc_filter=coverage.rc_filter,
            netlist_sha256=coach.netlist_sha256,
        ),
        pcb=pcb_inputs,
        usb_data_path=UsbDataPathCandidateInputs(authored_map=policy.usb_data_path_map),
    )
