"""Typed context for deterministic design-lint report disposition."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal, TypedDict

from .bus_signal_pairs import (
    ComplementaryPinFunctionAliasResolution,
)
from .can_peer_reference_models import CanPeerReferenceCoverageReport
from .can_termination_coverage_models import CanTerminationContractCoverageContext
from .component_peer_pin_models import ComponentPeerPinRuleCoverage
from .component_roles import ComponentRoleResolution
from .connector_coverage_models import ConnectorCoverageReport
from .connector_peer_pin_models import ConnectorPeerPinHeuristicCoverage
from .connector_return_distribution_models import ConnectorReturnDistributionCoverageReport
from .contract_coach_models import ContractCoachReport
from .control_input_models import ControlInputBiasHeuristicCoverage
from .crystal_network_models import CrystalNetworkCoverageReport
from .design_lint_candidate_inputs import DesignLintCandidateInputs
from .design_lint_component_coverage import ComponentMapCoverageInputs
from .design_lint_finding_models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_pcb_coverage_policy import (
    PcbMappedCoverageInputs,
    PcbMappedCoveragePolicyState,
)
from .design_lint_pcb_geometry_coverage_policy import (
    PcbInputCoverageInputs,
    PcbInputCoveragePolicyState,
)
from .design_lint_peer_evaluation import PeerDesignLintEvidence, PeerDesignLintScanInputs
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_power_connectivity_coverage_models import PowerConnectivityCoverageConfiguration
from .design_lint_power_supply_range_coverage_models import SupplyRangeCoverageConfiguration
from .design_lint_report_models import DesignLintReport
from .design_lint_return_path_coverage_models import PcbReturnPathCoverageConfiguration
from .design_lint_rule_models import DesignLintRuleCatalog
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate


class LegacyPcbCandidateArguments(TypedDict, total=False):
    """Keyword-only native/custom PCB candidate inputs kept for compatibility."""

    pcb_dru_rule_candidates: tuple[Candidate, ...]
    pcb_native_drc_candidates: tuple[Candidate, ...]
    pcb_thermal_via_coverage: PcbThermalViaCoverageReport | None
    pcb_component_inventory_coverage: PcbComponentInventoryCoverageReport | None


from .digital_peer_voltage_models import DigitalPeerVoltageRuleCoverage
from .external_protection_models import ExternalProtectionCoverageReport
from .i2c_address_models import I2cAddressCoverageReport
from .i2c_peer_reference_models import I2cPeerReferenceCoverageReport
from .i2c_pullup_models import I2cPullupHeuristicCoverage
from .models import (
    Digest,
    RepositoryPath,
)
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
from .pcb_thermal_via_models import PcbThermalViaCoverageReport
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport
from .rc_filter_models import RcFilterCoverageReport
from .regulator_feedback_models import RegulatorFeedbackCoverageReport
from .rs485_peer_reference_models import Rs485PeerReferenceCoverageReport
from .schematic_geometry import SchematicGeometryScan
from .schematic_geometry_models import SchematicGeometryCoverage
from .schematic_power_symbol_models import SchematicPowerSymbolNames
from .serial_peer_reference_models import SerialPeerReferenceCoverageReport
from .signal_divider_models import SignalDividerCoverageReport
from .spi_participants import SpiRosterContext
from .spi_peer_reference_models import SpiPeerReferenceCoverageReport
from .stm32_pin_map_models import Stm32PinMapCoverageReport
from .usb_c_ports import UsbCPortRosterContext
from .usb_peer_reference_models import UsbPeerReferenceCoverageReport


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationRequest:
    """Public evaluation inputs grouped for the staged lint workflow."""

    project_id: str
    coach: ContractCoachReport
    policy: DesignLintPolicy
    component_map_coverage: ComponentMapCoverageInputs
    power_connectivity_coverage_configuration: PowerConnectivityCoverageConfiguration | None = None
    supply_range_coverage_configuration: SupplyRangeCoverageConfiguration | None = None
    pcb_return_path_coverage_configuration: PcbReturnPathCoverageConfiguration | None = None
    schematic_geometry: SchematicGeometryScan | None = None
    geometry_coverage: SchematicGeometryCoverage | None = None
    schematic_power_symbols: SchematicPowerSymbolNames | None = None
    external_protection_coverage: ExternalProtectionCoverageReport | None = None
    pcb_decoupling_coverage: PcbDecouplingCoverageReport | None = None
    pcb_component_inventory_coverage: PcbComponentInventoryCoverageReport | None = None
    pcb_track_width_coverage: PcbTrackWidthCoverageReport | None = None
    stm32_pin_map_coverage: Stm32PinMapCoverageReport | None = None
    spi_roster: SpiRosterContext | None = None
    usb_c_port_roster: UsbCPortRosterContext | None = None
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage | None = None
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage | None = None
    can_termination_coverage: CanTerminationContractCoverageContext | None = None
    peer_scan_inputs: PeerDesignLintScanInputs = field(default_factory=PeerDesignLintScanInputs)
    pcb_input_coverage: PcbInputCoverageInputs = field(default_factory=PcbInputCoverageInputs)
    pcb_mapped_coverage: PcbMappedCoverageInputs = field(default_factory=PcbMappedCoverageInputs)
    pcb_dru_rule_candidates: tuple[Candidate, ...] = ()
    pcb_native_drc_candidates: tuple[Candidate, ...] = ()
    schematic_source_candidates: tuple[Candidate, ...] = ()
    pcb_source_candidates: tuple[Candidate, ...] = ()


@dataclass(frozen=True, slots=True)
class DesignLintResolvedCoverage:
    """Coverage evidence normalized for candidate evaluation and reporting."""

    geometry: SchematicGeometryCoverage
    i2c_address: I2cAddressCoverageReport
    external_protection: ExternalProtectionCoverageReport
    crystal_network: CrystalNetworkCoverageReport
    regulator_feedback: RegulatorFeedbackCoverageReport
    signal_divider: SignalDividerCoverageReport
    rc_filter: RcFilterCoverageReport
    connector_return_distribution: ConnectorReturnDistributionCoverageReport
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
    control_input_bias: ControlInputBiasHeuristicCoverage | None
    i2c_pullup_heuristic: I2cPullupHeuristicCoverage | None


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationPreparation:
    """Policy-resolved evidence and rule modes before theme candidate scans."""

    request: DesignLintEvaluationRequest
    catalog: DesignLintRuleCatalog
    source_hashes: Mapping[RepositoryPath, Digest]
    input_pcb_coverage: PcbInputCoveragePolicyState
    mapped_pcb_coverage: PcbMappedCoveragePolicyState
    coverage: DesignLintResolvedCoverage
    candidate_inputs: DesignLintCandidateInputs
    peer_evidence: PeerDesignLintEvidence
    component_role_resolution: ComponentRoleResolution
    complementary_alias_resolution: ComplementaryPinFunctionAliasResolution
    overrides: Mapping[str, DesignLintRuleOverride]
    ignores: Mapping[str, DesignLintIgnore]
    default_modes: Mapping[DesignLintRuleId, Literal["review", "block", "off"]]


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationPreparationResult:
    """Either the preparation stage is complete or it produced an early report."""

    prepared: DesignLintEvaluationPreparation | None = None
    report: DesignLintReport | None = None


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationCandidates:
    """Theme candidates and peer coverage found from prepared evidence."""

    items: tuple[Candidate, ...]
    connector_peer_pin_coverage: ConnectorPeerPinHeuristicCoverage | None
    component_peer_pin_coverage: tuple[ComponentPeerPinRuleCoverage, ...]
    digital_peer_voltage_coverage: tuple[DigitalPeerVoltageRuleCoverage, ...]
    usb_peer_reference_coverage: UsbPeerReferenceCoverageReport | None
    serial_peer_reference_coverage: SerialPeerReferenceCoverageReport | None
    i2c_peer_reference_coverage: I2cPeerReferenceCoverageReport | None
    spi_peer_reference_coverage: SpiPeerReferenceCoverageReport | None
    can_peer_reference_coverage: CanPeerReferenceCoverageReport | None
    rs485_peer_reference_coverage: Rs485PeerReferenceCoverageReport | None
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]


@dataclass(frozen=True, slots=True)
class DesignLintFindingDisposition:
    """Resolved finding list and ignore fingerprints observed in this evaluation."""

    seen: frozenset[str]
    findings: tuple[DesignLintFinding, ...]
    issue: str | None = None


@dataclass(frozen=True, slots=True)
class DesignLintEvaluationReportInput:
    """All independently resolved evidence needed to finalize one lint report."""

    project_id: str
    coach: ContractCoachReport
    policy: DesignLintPolicy
    catalog: DesignLintRuleCatalog
    source_hashes: Mapping[RepositoryPath, Digest]
    seen: frozenset[str]
    findings: tuple[DesignLintFinding, ...]
    geometry_coverage: SchematicGeometryCoverage
    component_role_resolution: ComponentRoleResolution
    complementary_alias_resolution: ComplementaryPinFunctionAliasResolution
    i2c_address_coverage: I2cAddressCoverageReport
    external_protection_coverage: ExternalProtectionCoverageReport
    crystal_network_coverage: CrystalNetworkCoverageReport
    regulator_feedback_coverage: RegulatorFeedbackCoverageReport
    signal_divider_coverage: SignalDividerCoverageReport
    rc_filter_coverage: RcFilterCoverageReport
    connector_return_distribution_coverage: ConnectorReturnDistributionCoverageReport
    pcb_decoupling_coverage: PcbDecouplingCoverageReport
    pcb_component_inventory_coverage: PcbComponentInventoryCoverageReport
    pcb_protection_path_coverage: PcbProtectionPathCoverageReport
    pcb_track_width_coverage: PcbTrackWidthCoverageReport
    pcb_reference_plane_coverage: PcbReferencePlaneCoverageReport
    pcb_switching_loop_coverage: PcbSwitchingLoopCoverageReport
    pcb_differential_pair_coverage: PcbDifferentialPairRuleCoverageReport
    pcb_signal_path_coverage: PcbSignalPathRuleCoverageReport
    pcb_keepout_coverage: PcbKeepoutCoverageReport
    pcb_rf_module_antenna_coverage: PcbRfModuleAntennaCoverageReport
    pcb_touch_pad_clearance_coverage: PcbTouchPadClearanceCoverageReport
    pcb_thermal_via_coverage: PcbThermalViaCoverageReport
    stm32_pin_map_coverage: Stm32PinMapCoverageReport
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...]
    connector_coverage: ConnectorCoverageReport | None
    connector_peer_pin_coverage: ConnectorPeerPinHeuristicCoverage | None
    component_peer_pin_coverage: tuple[ComponentPeerPinRuleCoverage, ...]
    digital_peer_voltage_coverage: tuple[DigitalPeerVoltageRuleCoverage, ...]
    usb_peer_reference_coverage: UsbPeerReferenceCoverageReport | None
    serial_peer_reference_coverage: SerialPeerReferenceCoverageReport | None
    i2c_peer_reference_coverage: I2cPeerReferenceCoverageReport | None
    spi_peer_reference_coverage: SpiPeerReferenceCoverageReport | None
    can_peer_reference_coverage: CanPeerReferenceCoverageReport | None
    rs485_peer_reference_coverage: Rs485PeerReferenceCoverageReport | None
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage | None
    i2c_pullup_heuristic_coverage: I2cPullupHeuristicCoverage | None
