"""Run theme candidate analyzers and source-bound peer coverage checks."""

from __future__ import annotations

from .can_peer_reference_coverage import can_peer_reference_coverage
from .component_peer_pin_candidate_types import ComponentPeerPinFindingCounts
from .component_peer_pin_coverage import (
    component_peer_pin_rule_coverage as resolve_component_peer_pin_rule_coverage,
)
from .connector_coverage import (
    source_matched_connector_peer_assignment_groups,
    source_matched_connector_pin_evidence,
)
from .connector_peer_pin_candidate_results import ConnectorPeerPinFindingCounts
from .connector_peer_pin_coverage import connector_peer_pin_heuristic_coverage
from .design_lint_candidate_aggregation import (
    scan_candidate_result,
)
from .design_lint_evaluation_types import (
    DesignLintEvaluationCandidates,
    DesignLintEvaluationPreparation,
)
from .design_lint_mapped_topology_coverage import mapped_topology_coverage_runs
from .design_lint_same_voltage_power_input_report_candidates import (
    same_voltage_power_input_source_rows_from_candidates,
)
from .design_lint_usb_data_path_report_sources import (
    attach_usb_data_path_report_source_scan,
)
from .i2c_peer_reference_coverage import i2c_peer_reference_coverage
from .peer_reference_candidate_keys import (
    PeerReferenceCandidateKeys,
    validate_peer_reference_candidate_partition,
)
from .rs485_peer_reference_coverage import rs485_peer_reference_coverage
from .spi_peer_reference_coverage import spi_peer_reference_coverage


def scan_evaluation_candidates(
    prepared: DesignLintEvaluationPreparation,
) -> DesignLintEvaluationCandidates:
    """Collect theme findings and the matching connector, peer, and map coverage."""
    request = prepared.request
    coach = request.coach
    policy = request.policy
    candidate_inputs = prepared.candidate_inputs
    peer_evidence = prepared.peer_evidence
    observed = candidate_inputs.observed
    scan_result = scan_candidate_result(candidate_inputs)
    items = scan_result.candidates
    i2c_peer_coverage = None
    spi_peer_coverage = None
    can_peer_coverage = None
    rs485_peer_coverage = None
    if coach.netlist_sha256 is not None:
        peer_keys = scan_result.peer_reference_keys
        i2c_peer_coverage = i2c_peer_reference_coverage(
            peer_evidence.i2c_peer_reference_scan,
            prepared.rule_modes,
            coach.netlist_sha256,
            candidate_bus_keys=peer_keys.i2c_buses,
        )
        spi_peer_coverage = spi_peer_reference_coverage(
            peer_evidence.spi_peer_reference_scan,
            prepared.rule_modes,
            coach.netlist_sha256,
            candidate_clock_keys=peer_keys.spi_clocks,
        )
        can_peer_coverage = can_peer_reference_coverage(
            peer_evidence.can_peer_reference_scan,
            prepared.rule_modes,
            coach.netlist_sha256,
            candidate_bus_keys=peer_keys.can_buses,
        )
        rs485_peer_coverage = rs485_peer_reference_coverage(
            peer_evidence.rs485_peer_reference_scan,
            prepared.rule_modes,
            coach.netlist_sha256,
            candidate_keys=peer_keys.rs485_pairs,
        )
    connector_peer_pin_coverage = (
        None
        if coach.netlist_sha256 is None
        else connector_peer_pin_heuristic_coverage(
            observed,
            coach.netlist_sha256,
            peer_evidence.reviewed_connector_references,
            source_matched_connector_pin_evidence(
                observed, request.component_map_coverage.connector_coverage
            ),
            source_matched_connector_peer_assignment_groups(
                observed, request.component_map_coverage.connector_coverage
            ),
            finding_counts=scan_result.connector_peer_pin_finding_counts,
        )
    )
    component_peer_pin_coverage = (
        ()
        if coach.netlist_sha256 is None
        else resolve_component_peer_pin_rule_coverage(
            peer_evidence.peer_pin_assignment_scans,
            prepared.rule_modes,
            finding_counts=scan_result.component_peer_pin_finding_counts,
            netlist_sha256=coach.netlist_sha256,
        )
    )
    mapped_check_runs = mapped_topology_coverage_runs(
        policy,
        prepared.rule_modes,
        scan_result.mapped_topology_finding_counts,
        coach.netlist_sha256,
    )
    mapped_check_runs = attach_usb_data_path_report_source_scan(
        mapped_check_runs,
        items,
        coach.netlist_sha256,
        candidate_inputs.usb_data_path,
        observed,
    )
    return DesignLintEvaluationCandidates(
        items=items,
        connector_peer_pin_coverage=connector_peer_pin_coverage,
        component_peer_pin_coverage=component_peer_pin_coverage,
        digital_peer_voltage_coverage=peer_evidence.digital_peer_voltage_coverage,
        usb_peer_reference_coverage=peer_evidence.usb_peer_reference_coverage,
        serial_peer_reference_coverage=peer_evidence.serial_peer_reference_coverage,
        i2c_peer_reference_coverage=i2c_peer_coverage,
        spi_peer_reference_coverage=spi_peer_coverage,
        can_peer_reference_coverage=can_peer_coverage,
        rs485_peer_reference_coverage=rs485_peer_coverage,
        peer_reference_candidates=scan_result.peer_reference_candidates,
        mapped_check_runs=mapped_check_runs,
        same_voltage_power_input_sources=same_voltage_power_input_source_rows_from_candidates(
            items,
            netlist_sha256=coach.netlist_sha256,
        ),
    )


def require_prepared_peer_coverage(
    prepared: DesignLintEvaluationPreparation,
    candidates: DesignLintEvaluationCandidates,
) -> None:
    """Require report coverage to match admitted peer scans and candidate identities."""
    peer_evidence = prepared.peer_evidence
    if candidates.digital_peer_voltage_coverage != peer_evidence.digital_peer_voltage_coverage:
        raise ValueError("Digital peer coverage must match the admitted scan")
    if candidates.usb_peer_reference_coverage != peer_evidence.usb_peer_reference_coverage:
        raise ValueError("USB peer coverage must match the admitted scan")
    if candidates.serial_peer_reference_coverage != peer_evidence.serial_peer_reference_coverage:
        raise ValueError("Serial peer coverage must match the admitted scan")

    peer_candidates = candidates.peer_reference_candidates
    validate_peer_reference_candidate_partition(candidates.items, peer_candidates)
    peer_keys = PeerReferenceCandidateKeys.from_candidates(peer_candidates)
    netlist_sha256 = prepared.request.coach.netlist_sha256
    if netlist_sha256 is None:
        expected_connector_peer_pin_coverage = None
        expected_component_coverage = ()
        expected_i2c_coverage = None
        expected_spi_coverage = None
        expected_can_coverage = None
        expected_rs485_coverage = None
    else:
        observed = prepared.candidate_inputs.observed
        connector_coverage = prepared.request.component_map_coverage.connector_coverage
        expected_connector_peer_pin_coverage = connector_peer_pin_heuristic_coverage(
            observed,
            netlist_sha256,
            peer_evidence.reviewed_connector_references,
            source_matched_connector_pin_evidence(observed, connector_coverage),
            source_matched_connector_peer_assignment_groups(observed, connector_coverage),
            finding_counts=ConnectorPeerPinFindingCounts.from_candidates(candidates.items),
        )
        expected_component_coverage = resolve_component_peer_pin_rule_coverage(
            peer_evidence.peer_pin_assignment_scans,
            prepared.rule_modes,
            ComponentPeerPinFindingCounts.from_candidates(candidates.items),
            netlist_sha256,
        )
        expected_i2c_coverage = i2c_peer_reference_coverage(
            peer_evidence.i2c_peer_reference_scan,
            prepared.rule_modes,
            netlist_sha256,
            candidate_bus_keys=peer_keys.i2c_buses,
        )
        expected_spi_coverage = spi_peer_reference_coverage(
            peer_evidence.spi_peer_reference_scan,
            prepared.rule_modes,
            netlist_sha256,
            candidate_clock_keys=peer_keys.spi_clocks,
        )
        expected_can_coverage = can_peer_reference_coverage(
            peer_evidence.can_peer_reference_scan,
            prepared.rule_modes,
            netlist_sha256,
            candidate_bus_keys=peer_keys.can_buses,
        )
        expected_rs485_coverage = rs485_peer_reference_coverage(
            peer_evidence.rs485_peer_reference_scan,
            prepared.rule_modes,
            netlist_sha256,
            candidate_keys=peer_keys.rs485_pairs,
        )

    if candidates.connector_peer_pin_coverage != expected_connector_peer_pin_coverage:
        raise ValueError("Connector peer-pin coverage must match admitted scans and candidates")
    if candidates.component_peer_pin_coverage != expected_component_coverage:
        raise ValueError("Component peer coverage must match admitted scans and candidates")
    if candidates.i2c_peer_reference_coverage != expected_i2c_coverage:
        raise ValueError("I2C peer coverage must match admitted scans and candidates")
    if candidates.spi_peer_reference_coverage != expected_spi_coverage:
        raise ValueError("SPI peer coverage must match admitted scans and candidates")
    if candidates.can_peer_reference_coverage != expected_can_coverage:
        raise ValueError("CAN peer coverage must match admitted scans and candidates")
    if candidates.rs485_peer_reference_coverage != expected_rs485_coverage:
        raise ValueError("RS-485 peer coverage must match admitted scans and candidates")
