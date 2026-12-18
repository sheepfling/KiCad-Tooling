"""Coverage records for project-mapped USB and power topologies."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping

from .design_lint_ic_decoupling_candidate_evidence import ic_decoupling_map_sha256
from .design_lint_mapped_topology_models import (
    DesignLintMappedCheckRun,
    MappedTopologyRuleId,
    MappedTopologyRuleMode,
)
from .design_lint_mapped_topology_results import MappedTopologyFindingCounts
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_rule_types import DesignLintRuleId
from .led_current_models import LedCurrentMap
from .led_current_range import led_current_map_sha256
from .oscillator_output_path_models import OscillatorOutputPathMap
from .power_path_models import PowerPathMap, power_path_map_sha256
from .power_sequence_models import PowerSequenceMap, power_sequence_map_sha256
from .usb_data_path_models import UsbDataPathMap, usb_data_path_map_sha256


def _mapped_check_run(
    rule_id: MappedTopologyRuleId,
    map_sha256: str | None,
    requirement_count: int,
    netlist_sha256: str | None,
    finding_count: int,
    mode: MappedTopologyRuleMode,
) -> DesignLintMappedCheckRun:
    if map_sha256 is None:
        if finding_count != 0:
            raise ValueError("Mapped findings require a project-authored map")
        return DesignLintMappedCheckRun(
            rule_id=rule_id,
            status="NOT_CONFIGURED",
            mode=mode,
            netlist_sha256=netlist_sha256,
            reason="No project-authored map was supplied for this check.",
        )
    if netlist_sha256 is None:
        return DesignLintMappedCheckRun(
            rule_id=rule_id,
            status="BLOCKED",
            mode=mode,
            map_sha256=map_sha256,
            requirement_count=requirement_count,
            finding_count=finding_count,
            reason="The evaluated netlist had no source-bound SHA-256.",
        )
    return DesignLintMappedCheckRun(
        rule_id=rule_id,
        status="EVALUATED",
        mode=mode,
        map_sha256=map_sha256,
        netlist_sha256=netlist_sha256,
        requirement_count=requirement_count,
        finding_count=finding_count,
    )


def mapped_topology_coverage_runs(
    policy: DesignLintPolicy,
    default_modes: Mapping[DesignLintRuleId, MappedTopologyRuleMode],
    finding_counts: MappedTopologyFindingCounts,
    netlist_sha256: str | None,
) -> tuple[DesignLintMappedCheckRun, ...]:
    """Summarize the evaluation state of exact USB, power-path, and sequence maps."""
    overrides = {item.rule_id: item for item in policy.effective_rules}
    usb_rule_id: MappedTopologyRuleId = "bus.usb_data_path_mismatch"
    power_path_rule_id: MappedTopologyRuleId = "power.mapped_series_path_mismatch"
    power_sequence_rule_id: MappedTopologyRuleId = "power.mapped_sequence_dependency_mismatch"
    usb_map: UsbDataPathMap | None = policy.usb_data_path_map
    power_path_map: PowerPathMap | None = policy.power_path_map
    power_sequence_map: PowerSequenceMap | None = policy.power_sequence_map
    oscillator_path_map: OscillatorOutputPathMap | None = policy.oscillator_output_path_map
    led_current_map: LedCurrentMap | None = policy.led_current_map
    return (
        _mapped_check_run(
            usb_rule_id,
            usb_data_path_map_sha256(usb_map),
            0 if usb_map is None else len(usb_map.interfaces) + len(usb_map.superspeed_interfaces),
            netlist_sha256,
            finding_counts.usb_data_path_mismatch,
            default_modes[usb_rule_id]
            if usb_rule_id not in overrides
            else overrides[usb_rule_id].mode,
        ),
        _mapped_check_run(
            power_path_rule_id,
            None if power_path_map is None else power_path_map_sha256(power_path_map),
            0 if power_path_map is None else len(power_path_map.paths),
            netlist_sha256,
            finding_counts.power_series_path_mismatch,
            default_modes[power_path_rule_id]
            if power_path_rule_id not in overrides
            else overrides[power_path_rule_id].mode,
        ),
        _mapped_check_run(
            power_sequence_rule_id,
            None if power_sequence_map is None else power_sequence_map_sha256(power_sequence_map),
            0
            if power_sequence_map is None
            else len(power_sequence_map.stages) + len(power_sequence_map.dependencies),
            netlist_sha256,
            finding_counts.power_sequence_dependency_mismatch,
            default_modes[power_sequence_rule_id]
            if power_sequence_rule_id not in overrides
            else overrides[power_sequence_rule_id].mode,
        ),
        _mapped_check_run(
            "oscillator.output_load_path_mismatch",
            None
            if oscillator_path_map is None
            else hashlib.sha256(oscillator_path_map.model_dump_json().encode("utf-8")).hexdigest(),
            0 if oscillator_path_map is None else len(oscillator_path_map.paths),
            netlist_sha256,
            finding_counts.oscillator_output_path_mismatch,
            default_modes["oscillator.output_load_path_mismatch"]
            if "oscillator.output_load_path_mismatch" not in overrides
            else overrides["oscillator.output_load_path_mismatch"].mode,
        ),
        _mapped_check_run(
            "power.ic_decoupling_below_project_minimum",
            None
            if policy.ic_decoupling_map is None
            else ic_decoupling_map_sha256(policy.ic_decoupling_map),
            0 if policy.ic_decoupling_map is None else len(policy.ic_decoupling_map.requirements),
            netlist_sha256,
            finding_counts.ic_decoupling_mismatch,
            default_modes["power.ic_decoupling_below_project_minimum"]
            if "power.ic_decoupling_below_project_minimum" not in overrides
            else overrides["power.ic_decoupling_below_project_minimum"].mode,
        ),
        _mapped_check_run(
            "power.ic_decoupling_pin_unreviewed",
            None
            if policy.ic_decoupling_map is None
            else ic_decoupling_map_sha256(policy.ic_decoupling_map),
            0 if policy.ic_decoupling_map is None else len(policy.ic_decoupling_map.requirements),
            netlist_sha256,
            finding_counts.ic_decoupling_coverage,
            default_modes["power.ic_decoupling_pin_unreviewed"]
            if "power.ic_decoupling_pin_unreviewed" not in overrides
            else overrides["power.ic_decoupling_pin_unreviewed"].mode,
        ),
        _mapped_check_run(
            "component.mapped_led_current_range_mismatch",
            None if led_current_map is None else led_current_map_sha256(led_current_map),
            0 if led_current_map is None else len(led_current_map.leds),
            netlist_sha256,
            finding_counts.led_current_range_mismatch,
            default_modes["component.mapped_led_current_range_mismatch"]
            if "component.mapped_led_current_range_mismatch" not in overrides
            else overrides["component.mapped_led_current_range_mismatch"].mode,
        ),
    )
