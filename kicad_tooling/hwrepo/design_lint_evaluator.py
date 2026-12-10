"""Public entry point for staged, source-bound design-lint evaluation."""

from __future__ import annotations

from typing_extensions import Unpack

from .connector_coverage_models import ConnectorCoverageReport
from .connector_return_distribution_models import ConnectorReturnDistributionCoverageReport
from .contract_coach_models import ContractCoachReport
from .control_input_models import ControlInputBiasHeuristicCoverage
from .crystal_network_models import CrystalNetworkCoverageReport
from .design_lint_component_coverage import ComponentMapCoverageInputs
from .design_lint_evaluation_candidates import scan_evaluation_candidates
from .design_lint_evaluation_preparation import prepare_evaluation
from .design_lint_evaluation_report import assemble_design_lint_report
from .design_lint_evaluation_report_inputs import (
    blocked_disposition_report,
    evaluation_report_input,
)
from .design_lint_evaluation_types import (
    DesignLintEvaluationRequest,
    LegacyDesignLintEvaluationArguments,
)
from .design_lint_finding_disposition import resolve_finding_dispositions
from .design_lint_pcb_coverage_policy import PcbMappedCoverageInputs
from .design_lint_pcb_geometry_coverage_policy import PcbInputCoverageInputs
from .design_lint_peer_evaluation import PeerDesignLintScanInputs
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_report_models import DesignLintReport
from .design_lint_report_policy_identity import require_report_project_policy_identity
from .digital_peer_voltage_types import DigitalPeerVoltageLintContext
from .external_protection_models import ExternalProtectionCoverageReport
from .i2c_address_models import I2cAddressCoverageReport
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_models import (
    PcbDifferentialPairRuleCoverageReport,
    PcbSignalPathRuleCoverageReport,
)
from .pcb_keepout_models import (
    PcbKeepoutCoverageReport,
)
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import (
    PcbSwitchingLoopCoverageReport,
)
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport
from .rc_filter_models import RcFilterCoverageReport
from .regulator_feedback_models import RegulatorFeedbackCoverageReport
from .rs485_peer_reference_types import Rs485PeerReferenceContext
from .schematic_geometry import SchematicGeometryScan
from .schematic_geometry_models import SchematicGeometryCoverage
from .serial_participants import SerialPeerRosterContext
from .signal_divider_models import SignalDividerCoverageReport
from .spi_participants import SpiRosterContext
from .stm32_pin_map_models import Stm32PinMapCoverageReport
from .usb_c_ports import UsbCPortRosterContext


def evaluate(
    project_id: str,
    coach: ContractCoachReport,
    policy: DesignLintPolicy,
    connector_coverage: ConnectorCoverageReport | None = None,
    schematic_geometry: SchematicGeometryScan | None = None,
    geometry_coverage: SchematicGeometryCoverage | None = None,
    i2c_address_coverage: I2cAddressCoverageReport | None = None,
    external_protection_coverage: ExternalProtectionCoverageReport | None = None,
    crystal_network_coverage: CrystalNetworkCoverageReport | None = None,
    regulator_feedback_coverage: RegulatorFeedbackCoverageReport | None = None,
    signal_divider_coverage: SignalDividerCoverageReport | None = None,
    rc_filter_coverage: RcFilterCoverageReport | None = None,
    connector_return_distribution_coverage: ConnectorReturnDistributionCoverageReport | None = None,
    pcb_decoupling_coverage: PcbDecouplingCoverageReport | None = None,
    pcb_protection_path_coverage: PcbProtectionPathCoverageReport | None = None,
    pcb_track_width_coverage: PcbTrackWidthCoverageReport | None = None,
    pcb_switching_loop_coverage: PcbSwitchingLoopCoverageReport | None = None,
    pcb_differential_pair_coverage: PcbDifferentialPairRuleCoverageReport | None = None,
    stm32_pin_map_coverage: Stm32PinMapCoverageReport | None = None,
    spi_roster: SpiRosterContext | None = None,
    usb_c_port_roster: UsbCPortRosterContext | None = None,
    pcb_reference_plane_coverage: PcbReferencePlaneCoverageReport | None = None,
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage | None = None,
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage | None = None,
    digital_peer_voltage_context: DigitalPeerVoltageLintContext | None = None,
    serial_peer_roster: SerialPeerRosterContext | None = None,
    rs485_peer_reference_context: Rs485PeerReferenceContext | None = None,
    pcb_signal_path_coverage: PcbSignalPathRuleCoverageReport | None = None,
    pcb_keepout_coverage: PcbKeepoutCoverageReport | None = None,
    pcb_rf_module_antenna_coverage: PcbRfModuleAntennaCoverageReport | None = None,
    pcb_touch_pad_clearance_coverage: PcbTouchPadClearanceCoverageReport | None = None,
    pcb_component_inventory_coverage: PcbComponentInventoryCoverageReport | None = None,
    **legacy_arguments: Unpack[LegacyDesignLintEvaluationArguments],
) -> DesignLintReport:
    """Apply project policy to findings while preserving the established call shape."""
    request = DesignLintEvaluationRequest(
        project_id=project_id,
        coach=coach,
        policy=policy,
        component_map_coverage=ComponentMapCoverageInputs(
            connector_coverage=connector_coverage,
            i2c_address_coverage=i2c_address_coverage,
            crystal_network_coverage=crystal_network_coverage,
            regulator_feedback_coverage=regulator_feedback_coverage,
            signal_divider_coverage=signal_divider_coverage,
            rc_filter_coverage=rc_filter_coverage,
            connector_return_distribution_coverage=connector_return_distribution_coverage,
        ),
        current_interface_catalog_source_identity=legacy_arguments.get(
            "current_interface_catalog_source_identity"
        ),
        schematic_geometry=schematic_geometry,
        geometry_coverage=geometry_coverage,
        external_protection_coverage=external_protection_coverage,
        pcb_decoupling_coverage=pcb_decoupling_coverage,
        pcb_track_width_coverage=pcb_track_width_coverage,
        stm32_pin_map_coverage=stm32_pin_map_coverage,
        spi_roster=spi_roster,
        usb_c_port_roster=usb_c_port_roster,
        control_input_bias_coverage=control_input_bias_coverage,
        i2c_pullup_heuristic_coverage=i2c_pullup_heuristic_coverage,
        peer_scan_inputs=PeerDesignLintScanInputs(
            digital_peer_voltage_context=digital_peer_voltage_context,
            serial_peer_roster=serial_peer_roster,
            rs485_peer_reference_context=rs485_peer_reference_context,
        ),
        pcb_input_coverage=PcbInputCoverageInputs(
            signal_path=pcb_signal_path_coverage,
            keepout=pcb_keepout_coverage,
            rf_antenna=pcb_rf_module_antenna_coverage,
            touch_pad_clearance=pcb_touch_pad_clearance_coverage,
            thermal_via=legacy_arguments.get("pcb_thermal_via_coverage"),
        ),
        pcb_mapped_coverage=PcbMappedCoverageInputs(
            differential_pair=pcb_differential_pair_coverage,
            switching_loop=pcb_switching_loop_coverage,
            reference_plane=pcb_reference_plane_coverage,
            protection_path=pcb_protection_path_coverage,
        ),
        pcb_component_inventory_coverage=pcb_component_inventory_coverage,
        pcb_dru_rule_candidates=legacy_arguments.get("pcb_dru_rule_candidates", ()),
        pcb_native_drc_candidates=legacy_arguments.get("pcb_native_drc_candidates", ()),
        current_pcb_drc_source_identity=legacy_arguments.get("current_pcb_drc_source_identity"),
        pcb_drc_global_severity_source_scan=legacy_arguments.get(
            "pcb_drc_global_severity_source_scan"
        ),
        pcb_dru_rule_report_source_scan=legacy_arguments.get("pcb_dru_rule_report_source_scan"),
        pcb_drc_exclusion_report_source_scan=legacy_arguments.get(
            "pcb_drc_exclusion_report_source_scan"
        ),
        electrical_contract_source_identity=legacy_arguments.get(
            "electrical_contract_source_identity"
        ),
    )

    return evaluate_request(request)


def evaluate_request(request: DesignLintEvaluationRequest) -> DesignLintReport:
    """Evaluate one prepared request without unpacking it into a legacy API."""
    result = prepare_evaluation(request)
    if result.report is not None:
        report = result.report
    else:
        prepared = result.prepared
        if prepared is None:
            raise RuntimeError(
                "Design-lint preparation returned neither a report nor prepared state"
            )
        candidate_results = scan_evaluation_candidates(prepared)
        disposition = resolve_finding_dispositions(prepared, candidate_results)
        if disposition.issue is not None:
            report = blocked_disposition_report(prepared, candidate_results, disposition.issue)
        else:
            report = assemble_design_lint_report(
                evaluation_report_input(prepared, candidate_results, disposition)
            )
    return require_report_project_policy_identity(report, request.project_policy_identity)
