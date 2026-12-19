"""Project-owned design-lint policy and its shared typed requirements."""

from __future__ import annotations

from typing import Literal

from pydantic import field_validator, model_validator

from .component_role_models import ComponentRoleMap
from .component_transformer_winding_map_models import TransformerWindingMap
from .connector_return_distribution_models import ConnectorReturnDistributionMap
from .connector_stateful_contact_models import ConnectorStatefulContactMap
from .crystal_network_models import CrystalNetworkMap
from .design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from .design_lint_ignore_expiry import decision_expired, validate_review_day
from .external_protection_models import ExternalProtectionMap
from .i2c_address_models import I2cAddressMap
from .ic_decoupling_map_consistency import validate_decoupling_map_consistency
from .ic_decoupling_models import IcDecouplingMap
from .led_current_models import LedCurrentMap
from .model_primitives import StrictModel
from .oscillator_output_path_models import OscillatorOutputPathMap
from .pcb_board_thickness_models import PcbBoardThicknessMap
from .pcb_clearance_minimum_models import PcbClearanceMinimumMap
from .pcb_connection_width_minimum_models import PcbConnectionWidthMinimumMap
from .pcb_copper_edge_clearance_minimum_models import PcbCopperEdgeClearanceMinimumMap
from .pcb_copper_hole_clearance_minimum_models import PcbCopperHoleClearanceMinimumMap
from .pcb_copper_stack_models import PcbCopperStackMap
from .pcb_creepage_rule_models import PcbCreepageRuleMap
from .pcb_decoupling_models import PcbDecouplingMap
from .pcb_drc_models import PcbDifferentialPairRuleMap, PcbSignalPathRuleMap
from .pcb_drill_minimum_models import PcbDrillMinimumMap
from .pcb_hole_to_hole_clearance_minimum_models import PcbHoleToHoleClearanceMinimumMap
from .pcb_keepout_models import PcbKeepoutMap
from .pcb_mask_expansion_models import PcbMaskExpansionMap
from .pcb_mechanical_edge_models import PcbMechanicalEdgeClearanceMap
from .pcb_microvia_diameter_minimum_models import PcbMicroviaDiameterMinimumMap
from .pcb_microvia_drill_minimum_models import PcbMicroviaDrillMinimumMap
from .pcb_pad_via_span import PcbPadViaSpanMap
from .pcb_paste_aperture_models import PcbPasteApertureMap
from .pcb_paste_margin_models import PcbPasteMarginMap
from .pcb_paste_ratio_models import PcbPasteRatioMap
from .pcb_physical_clearance_rule_models import PcbPhysicalClearanceRuleMap
from .pcb_physical_hole_rule_models import PcbPhysicalHoleClearanceRuleMap
from .pcb_placed_microvia_annular import PcbPlacedMicroviaAnnularMap
from .pcb_placed_microvia_diameter import PcbPlacedMicroviaDiameterMap
from .pcb_placed_microvia_drill import PcbPlacedMicroviaDrillMap
from .pcb_placed_via_annular import PcbPlacedViaAnnularMap
from .pcb_placed_via_aspect import PcbPlacedViaAspectMap
from .pcb_placed_via_diameter import PcbPlacedViaDiameterMap
from .pcb_placed_via_drill import PcbPlacedViaDrillMap
from .pcb_protection_path_models import PcbProtectionPathMap
from .pcb_reference_plane_models import PcbReferencePlaneMap
from .pcb_required_fitted_reference_models import PcbRequiredFittedReferenceMap
from .pcb_required_via_span import PcbRequiredViaSpanMap
from .pcb_rf_antenna_models import PcbRfModuleAntennaMap
from .pcb_silkscreen_clearance_minimum_models import PcbSilkscreenClearanceMinimumMap
from .pcb_silkscreen_text_height_minimum_models import PcbSilkscreenTextHeightMinimumMap
from .pcb_silkscreen_text_thickness_minimum_models import PcbSilkscreenTextThicknessMinimumMap
from .pcb_solder_mask_web_minimum_models import PcbSolderMaskWebMinimumMap
from .pcb_stack_scope_consistency import (
    validate_protection_stack_consistency,
    validate_thermal_stack_consistency,
    validate_track_stack_consistency,
)
from .pcb_switching_loop_models import PcbSwitchingLoopMap
from .pcb_thermal_spoke_minimum_models import PcbThermalSpokeMinimumMap
from .pcb_thermal_via_map_consistency import validate_thermal_via_map_consistency
from .pcb_thermal_via_models import PcbThermalViaMap
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceMap
from .pcb_track_floor_consistency import validate_track_floor_consistency
from .pcb_track_width_models import PcbTrackWidthMap, PcbTrackWidthMinimumMap
from .pcb_via_annular_width_models import PcbViaAnnularWidthMap
from .pcb_via_diameter_models import PcbViaDiameterMinimumMap
from .pcb_via_under_body_models import PcbViaUnderBodyConfig
from .pcb_zone_clearance_models import PcbZoneClearanceMap
from .pcb_zone_fill_mode_models import PcbZoneFillModeMap
from .pcb_zone_hatch_border_models import PcbZoneHatchBorderMap
from .pcb_zone_hatch_gap_models import PcbZoneHatchGapMap
from .pcb_zone_hatch_hole_area_models import PcbZoneHatchHoleAreaMap
from .pcb_zone_hatch_orientation_models import PcbZoneHatchOrientationMap
from .pcb_zone_hatch_smoothing_models import PcbZoneHatchSmoothingMap
from .pcb_zone_hatch_smoothing_value_models import PcbZoneHatchSmoothingValueMap
from .pcb_zone_hatch_thickness_models import PcbZoneHatchThicknessMap
from .pcb_zone_island_area_models import PcbZoneIslandAreaMap
from .pcb_zone_island_removal_models import PcbZoneIslandRemovalMap
from .pcb_zone_mode_consistency import (
    validate_zone_hatch_mode_consistency,
    validate_zone_island_mode_consistency,
    validate_zone_thermal_mode_consistency,
)
from .pcb_zone_pad_connection_models import PcbZonePadConnectionMap
from .pcb_zone_priority_models import PcbZonePriorityMap
from .pcb_zone_thermal_gap_models import PcbZoneThermalGapMap
from .pcb_zone_thermal_width_models import PcbZoneThermalWidthMap
from .pcb_zone_thickness_models import PcbZoneThicknessMap
from .power_path_models import PowerPathMap
from .power_sequence_models import PowerSequenceMap
from .rc_filter_models import RcFilterMap
from .regulator_feedback_models import RegulatorFeedbackMap
from .regulator_passive_models import RegulatorPassiveTopologyMap
from .signal_divider_models import SignalDividerMap
from .signal_pair_models import ComplementaryPinFunctionAliasMap
from .stm32_pin_map_models import Stm32CubeMxPinMap
from .usb_data_path_models import UsbDataPathMap


class DesignLintPolicy(StrictModel):
    """Project-owned review decisions; no observed netlist values become requirements."""

    schema_version: Literal["1"] = "1"
    review_date: str | None = None
    rules: tuple[DesignLintRuleOverride, ...] = ()
    ignores: tuple[DesignLintIgnore, ...] = ()
    component_role_map: ComponentRoleMap | None = None
    complementary_pin_function_alias_map: ComplementaryPinFunctionAliasMap | None = None
    stm32_pin_maps: tuple[Stm32CubeMxPinMap, ...] = ()
    i2c_address_map: I2cAddressMap | None = None
    external_protection_map: ExternalProtectionMap | None = None
    usb_data_path_map: UsbDataPathMap | None = None
    power_path_map: PowerPathMap | None = None
    power_sequence_map: PowerSequenceMap | None = None
    ic_decoupling_map: IcDecouplingMap | None = None
    crystal_network_map: CrystalNetworkMap | None = None
    oscillator_output_path_map: OscillatorOutputPathMap | None = None
    regulator_feedback_map: RegulatorFeedbackMap | None = None
    signal_divider_map: SignalDividerMap | None = None
    led_current_map: LedCurrentMap | None = None
    transformer_winding_map: TransformerWindingMap | None = None
    regulator_passive_topology_map: RegulatorPassiveTopologyMap | None = None
    rc_filter_map: RcFilterMap | None = None
    connector_return_distribution_map: ConnectorReturnDistributionMap | None = None
    connector_stateful_contact_map: ConnectorStatefulContactMap | None = None
    pcb_decoupling_map: PcbDecouplingMap | None = None
    pcb_protection_path_map: PcbProtectionPathMap | None = None
    pcb_connection_width_minimum_map: PcbConnectionWidthMinimumMap | None = None
    pcb_zone_thickness_map: PcbZoneThicknessMap | None = None
    pcb_zone_pad_connection_map: PcbZonePadConnectionMap | None = None
    pcb_zone_priority_map: PcbZonePriorityMap | None = None
    pcb_zone_island_removal_map: PcbZoneIslandRemovalMap | None = None
    pcb_zone_fill_mode_map: PcbZoneFillModeMap | None = None
    pcb_zone_island_area_map: PcbZoneIslandAreaMap | None = None
    pcb_zone_clearance_map: PcbZoneClearanceMap | None = None
    pcb_zone_hatch_smoothing_value_map: PcbZoneHatchSmoothingValueMap | None = None
    pcb_zone_hatch_smoothing_map: PcbZoneHatchSmoothingMap | None = None
    pcb_zone_hatch_border_map: PcbZoneHatchBorderMap | None = None
    pcb_zone_hatch_hole_area_map: PcbZoneHatchHoleAreaMap | None = None
    pcb_zone_hatch_orientation_map: PcbZoneHatchOrientationMap | None = None
    pcb_zone_hatch_thickness_map: PcbZoneHatchThicknessMap | None = None
    pcb_zone_hatch_gap_map: PcbZoneHatchGapMap | None = None
    pcb_zone_thermal_gap_map: PcbZoneThermalGapMap | None = None
    pcb_zone_thermal_width_map: PcbZoneThermalWidthMap | None = None
    pcb_thermal_spoke_minimum_map: PcbThermalSpokeMinimumMap | None = None
    pcb_copper_stack_map: PcbCopperStackMap | None = None
    pcb_board_thickness_map: PcbBoardThicknessMap | None = None
    pcb_track_width_map: PcbTrackWidthMap | None = None
    pcb_track_width_minimum_map: PcbTrackWidthMinimumMap | None = None
    pcb_clearance_minimum_map: PcbClearanceMinimumMap | None = None
    pcb_copper_edge_clearance_minimum_map: PcbCopperEdgeClearanceMinimumMap | None = None
    pcb_copper_hole_clearance_minimum_map: PcbCopperHoleClearanceMinimumMap | None = None
    pcb_hole_to_hole_clearance_minimum_map: PcbHoleToHoleClearanceMinimumMap | None = None
    pcb_silkscreen_clearance_minimum_map: PcbSilkscreenClearanceMinimumMap | None = None
    pcb_physical_clearance_rule_map: PcbPhysicalClearanceRuleMap | None = None
    pcb_physical_hole_clearance_rule_map: PcbPhysicalHoleClearanceRuleMap | None = None
    pcb_creepage_rule_map: PcbCreepageRuleMap | None = None
    pcb_paste_aperture_map: PcbPasteApertureMap | None = None
    pcb_paste_margin_map: PcbPasteMarginMap | None = None
    pcb_paste_ratio_map: PcbPasteRatioMap | None = None
    pcb_mask_expansion_map: PcbMaskExpansionMap | None = None
    pcb_solder_mask_web_minimum_map: PcbSolderMaskWebMinimumMap | None = None
    pcb_silkscreen_text_height_minimum_map: PcbSilkscreenTextHeightMinimumMap | None = None
    pcb_silkscreen_text_thickness_minimum_map: PcbSilkscreenTextThicknessMinimumMap | None = None
    pcb_reference_plane_map: PcbReferencePlaneMap | None = None
    pcb_switching_loop_map: PcbSwitchingLoopMap | None = None
    pcb_differential_pair_rule_map: PcbDifferentialPairRuleMap | None = None
    pcb_signal_path_rule_map: PcbSignalPathRuleMap | None = None
    pcb_drill_minimum_map: PcbDrillMinimumMap | None = None
    pcb_microvia_drill_minimum_map: PcbMicroviaDrillMinimumMap | None = None
    pcb_microvia_diameter_minimum_map: PcbMicroviaDiameterMinimumMap | None = None
    pcb_via_annular_width_map: PcbViaAnnularWidthMap | None = None
    pcb_via_diameter_minimum_map: PcbViaDiameterMinimumMap | None = None
    pcb_keepout_map: PcbKeepoutMap | None = None
    pcb_mechanical_edge_clearance_map: PcbMechanicalEdgeClearanceMap | None = None
    pcb_rf_module_antenna_map: PcbRfModuleAntennaMap | None = None
    pcb_touch_pad_clearance_map: PcbTouchPadClearanceMap | None = None
    pcb_thermal_via_map: PcbThermalViaMap | None = None
    pcb_pad_via_span_map: PcbPadViaSpanMap | None = None
    pcb_required_via_span_map: PcbRequiredViaSpanMap | None = None
    pcb_placed_via_aspect_map: PcbPlacedViaAspectMap | None = None
    pcb_placed_via_diameter_map: PcbPlacedViaDiameterMap | None = None
    pcb_placed_via_drill_map: PcbPlacedViaDrillMap | None = None
    pcb_placed_via_annular_map: PcbPlacedViaAnnularMap | None = None
    pcb_placed_microvia_annular_map: PcbPlacedMicroviaAnnularMap | None = None
    pcb_placed_microvia_diameter_map: PcbPlacedMicroviaDiameterMap | None = None
    pcb_placed_microvia_drill_map: PcbPlacedMicroviaDrillMap | None = None
    pcb_via_under_body: PcbViaUnderBodyConfig | None = None
    pcb_required_fitted_reference_map: PcbRequiredFittedReferenceMap | None = None

    @field_validator("review_date")
    @classmethod
    def validate_review_date(cls, value: str | None) -> str | None:
        return validate_review_day(value)

    @property
    def effective_rules(self) -> tuple[DesignLintRuleOverride, ...]:
        """Return active decisions for every analysis and native capture lane."""
        return tuple(rule for rule in self.rules if not decision_expired(rule, self.review_date))

    @model_validator(mode="after")
    def unique_decisions(self) -> DesignLintPolicy:
        validate_decoupling_map_consistency(self.ic_decoupling_map, self.pcb_decoupling_map)
        validate_thermal_via_map_consistency(
            self.pcb_thermal_via_map, self.ic_decoupling_map, self.pcb_decoupling_map
        )
        validate_thermal_stack_consistency(self.pcb_copper_stack_map, self.pcb_thermal_via_map)
        validate_track_stack_consistency(self.pcb_copper_stack_map, self.pcb_track_width_map)
        validate_track_floor_consistency(self.pcb_track_width_minimum_map, self.pcb_track_width_map)
        validate_zone_island_mode_consistency(
            self.pcb_zone_island_area_map, self.pcb_zone_island_removal_map
        )
        validate_zone_thermal_mode_consistency(
            self.pcb_zone_pad_connection_map,
            self.pcb_zone_thermal_gap_map,
            self.pcb_zone_thermal_width_map,
        )
        validate_zone_hatch_mode_consistency(
            self.pcb_zone_fill_mode_map,
            (
                self.pcb_zone_hatch_border_map,
                self.pcb_zone_hatch_gap_map,
                self.pcb_zone_hatch_hole_area_map,
                self.pcb_zone_hatch_orientation_map,
                self.pcb_zone_hatch_smoothing_map,
                self.pcb_zone_hatch_smoothing_value_map,
                self.pcb_zone_hatch_thickness_map,
            ),
        )
        validate_protection_stack_consistency(
            self.pcb_copper_stack_map, self.pcb_protection_path_map
        )
        if len({item.rule_id for item in self.rules}) != len(self.rules):
            raise ValueError("design_lint rule overrides must be unique")
        if len({item.fingerprint for item in self.ignores}) != len(self.ignores):
            raise ValueError("design_lint ignores must have unique fingerprints")
        if self.review_date is None and any(
            item.valid_through for item in (*self.ignores, *self.rules)
        ):
            raise ValueError("Expiring design-lint decisions require an explicit review date")
        if len({item.id.casefold() for item in self.stm32_pin_maps}) != len(self.stm32_pin_maps):
            raise ValueError("STM32 CubeMX pin-map IDs must be unique")
        if len({item.reference.casefold() for item in self.stm32_pin_maps}) != len(
            self.stm32_pin_maps
        ):
            raise ValueError("An MCU reference can appear in only one CubeMX pin map")
        return self
