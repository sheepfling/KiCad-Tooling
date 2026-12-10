"""Shared typed coverage evidence and classification for report status."""

from __future__ import annotations

from dataclasses import dataclass

from .connector_coverage_models import ConnectorCoverageReport
from .connector_peer_pin_models import ConnectorPeerPinHeuristicCoverage
from .connector_return_distribution_models import ConnectorReturnDistributionCoverageReport
from .control_input_models import ControlInputBiasHeuristicCoverage
from .crystal_network_models import CrystalNetworkCoverageReport
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .external_protection_models import ExternalProtectionCoverageReport
from .i2c_address_models import I2cAddressCoverageReport
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_models import PcbDifferentialPairRuleCoverageReport, PcbSignalPathRuleCoverageReport
from .pcb_keepout_models import PcbKeepoutCoverageReport
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .pcb_thermal_via_models import PcbThermalViaCoverageReport
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport
from .rc_filter_models import RcFilterCoverageReport
from .regulator_feedback_models import RegulatorFeedbackCoverageReport
from .schematic_geometry_models import SchematicGeometryCoverage
from .signal_divider_models import SignalDividerCoverageReport
from .stm32_pin_map_models import Stm32PinMapCoverageReport


@dataclass(frozen=True, slots=True)
class DesignLintResolvedCoverage:
    """Normalized coverage shared by evaluation and report restoration."""

    geometry: SchematicGeometryCoverage
    i2c_address: I2cAddressCoverageReport
    external_protection: ExternalProtectionCoverageReport
    crystal_network: CrystalNetworkCoverageReport
    regulator_feedback: RegulatorFeedbackCoverageReport
    signal_divider: SignalDividerCoverageReport
    rc_filter: RcFilterCoverageReport
    connector_return_distribution: ConnectorReturnDistributionCoverageReport
    connector_coverage: ConnectorCoverageReport | None
    pcb_decoupling: PcbDecouplingCoverageReport
    pcb_component_inventory: PcbComponentInventoryCoverageReport
    pcb_protection_path: PcbProtectionPathCoverageReport
    pcb_track_width: PcbTrackWidthCoverageReport
    pcb_reference_plane: PcbReferencePlaneCoverageReport
    pcb_switching_loop: PcbSwitchingLoopCoverageReport
    pcb_differential_pair: PcbDifferentialPairRuleCoverageReport
    pcb_signal_path: PcbSignalPathRuleCoverageReport
    pcb_keepout: PcbKeepoutCoverageReport
    pcb_rf_module_antenna: PcbRfModuleAntennaCoverageReport
    pcb_touch_pad_clearance: PcbTouchPadClearanceCoverageReport
    pcb_thermal_via: PcbThermalViaCoverageReport
    stm32_pin_map: Stm32PinMapCoverageReport
    control_input_bias: ControlInputBiasHeuristicCoverage
    i2c_pullup_heuristic: I2cPullupHeuristicCoverage


@dataclass(frozen=True, slots=True)
class DesignLintStatusEvidence:
    """Status-bearing evidence assembled from evaluation or a restored report."""

    coverage: DesignLintResolvedCoverage
    connector_peer_pin_coverage: ConnectorPeerPinHeuristicCoverage | None
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]


@dataclass(frozen=True, slots=True)
class DesignLintStatusEvidenceFacts:
    """Coverage-derived blocker and review facts before precedence is applied."""

    blocked_evidence: bool
    review_evidence: bool


def classify_design_lint_status_evidence(
    evidence: DesignLintStatusEvidence,
) -> DesignLintStatusEvidenceFacts:
    """Classify every serialized status-bearing coverage and mapped-run state."""
    coverage = evidence.coverage
    blocking_statuses: tuple[str, ...] = (
        coverage.geometry.status,
        coverage.i2c_address.status,
        coverage.external_protection.status,
        coverage.crystal_network.status,
        coverage.regulator_feedback.status,
        coverage.signal_divider.status,
        coverage.rc_filter.status,
        coverage.connector_return_distribution.status,
        coverage.control_input_bias.status,
        coverage.i2c_pullup_heuristic.status,
        coverage.pcb_decoupling.status,
        coverage.pcb_component_inventory.status,
        coverage.pcb_component_inventory.required_fitted_reference_coverage.status,
        coverage.pcb_protection_path.status,
        coverage.pcb_track_width.status,
        coverage.pcb_reference_plane.status,
        coverage.pcb_switching_loop.status,
        coverage.pcb_differential_pair.status,
        coverage.pcb_signal_path.status,
        coverage.pcb_keepout.status,
        coverage.pcb_rf_module_antenna.status,
        coverage.pcb_touch_pad_clearance.status,
        coverage.pcb_thermal_via.status,
        coverage.stm32_pin_map.status,
    )
    if coverage.connector_coverage is not None:
        blocking_statuses += (coverage.connector_coverage.status,)

    review_statuses: tuple[str, ...] = (
        coverage.i2c_address.status,
        coverage.crystal_network.status,
        coverage.regulator_feedback.status,
        coverage.signal_divider.status,
        coverage.rc_filter.status,
        coverage.connector_return_distribution.status,
        coverage.pcb_decoupling.status,
        coverage.pcb_protection_path.status,
        coverage.pcb_track_width.status,
        coverage.pcb_reference_plane.status,
        coverage.pcb_switching_loop.status,
        coverage.pcb_differential_pair.status,
        coverage.pcb_signal_path.status,
        coverage.pcb_keepout.status,
        coverage.pcb_rf_module_antenna.status,
        coverage.pcb_touch_pad_clearance.status,
        coverage.pcb_thermal_via.status,
        coverage.stm32_pin_map.status,
    )
    connector_coverage_needs_review = (
        coverage.connector_coverage is not None and coverage.connector_coverage.status != "COMPLETE"
    )
    connector_peer_inventory_incomplete = (
        evidence.connector_peer_pin_coverage is not None
        and evidence.connector_peer_pin_coverage.status == "INCOMPLETE_PIN_INVENTORY"
    )
    return DesignLintStatusEvidenceFacts(
        blocked_evidence=(
            "BLOCKED" in blocking_statuses
            or any(run.status == "BLOCKED" for run in evidence.mapped_check_runs)
        ),
        review_evidence=(
            coverage.geometry.status in {"PARTIAL", "UNSUPPORTED"}
            or "INCOMPLETE" in review_statuses
            or connector_coverage_needs_review
            or connector_peer_inventory_incomplete
        ),
    )
