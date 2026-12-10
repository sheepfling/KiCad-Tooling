"""Normalize source-bound PCB geometry coverage and project map policy."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Literal

from .design_lint_pcb_coverage_common import map_sha256
from .design_lint_policy_indexes import (
    DesignLintPolicyIndexes,
    policy_indexes_for,
)
from .design_lint_policy_models import DesignLintPolicy
from .pcb_board_source_binding import pcb_mapped_source_mismatch
from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_drc_models import PcbSignalPathRuleCoverageReport
from .pcb_drc_source_evidence import drc_coverage_matches_sources
from .pcb_keepout_models import PcbKeepoutCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_thermal_via_models import (
    PcbThermalViaCoverageReport,
    pcb_thermal_via_map_sha256,
)
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport
from .source_state_models import SourceHashInventory


@dataclass(frozen=True, slots=True)
class PcbInputCoverageInputs:
    """Optional geometry reports before policy and source binding are applied."""

    decoupling: PcbDecouplingCoverageReport | None = None
    signal_path: PcbSignalPathRuleCoverageReport | None = None
    keepout: PcbKeepoutCoverageReport | None = None
    rf_antenna: PcbRfModuleAntennaCoverageReport | None = None
    touch_pad_clearance: PcbTouchPadClearanceCoverageReport | None = None
    thermal_via: PcbThermalViaCoverageReport | None = None


@dataclass(frozen=True, slots=True)
class PcbInputCoveragePolicyState:
    """Coverage reports normalized against PCB policy maps and current sources."""

    decoupling: PcbDecouplingCoverageReport
    signal_path: PcbSignalPathRuleCoverageReport
    keepout: PcbKeepoutCoverageReport
    rf_antenna: PcbRfModuleAntennaCoverageReport
    touch_pad_clearance: PcbTouchPadClearanceCoverageReport
    thermal_via: PcbThermalViaCoverageReport


def _normalize_pcb_decoupling_coverage(
    coverage: PcbDecouplingCoverageReport | None,
    *,
    has_map: bool,
    map_digest: str | None,
    mode: Literal["review", "block", "off"],
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
) -> PcbDecouplingCoverageReport:
    """Keep decoupling evidence bound to the active map and native sources."""
    if mode == "off":
        return PcbDecouplingCoverageReport(status="DISABLED", mode="off", map_sha256=map_digest)
    if not has_map:
        if coverage is not None and coverage.status in {"COMPLETE", "INCOMPLETE"}:
            return PcbDecouplingCoverageReport(
                status="BLOCKED",
                issue="Decoupling coverage has no current project-authored map",
            )
        return coverage or PcbDecouplingCoverageReport()
    if coverage is None:
        return PcbDecouplingCoverageReport(
            status="BLOCKED",
            mode=mode,
            map_sha256=map_digest,
            issue="Source-bound native PCB geometry was not supplied for the decoupling map",
        )
    if coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        coverage.status in {"COMPLETE", "INCOMPLETE"} and coverage.map_sha256 != map_digest
    ):
        return PcbDecouplingCoverageReport(
            status="BLOCKED",
            mode=mode,
            map_sha256=map_digest,
            issue="Decoupling coverage does not bind the current project-authored map",
        )
    if coverage.status in {"COMPLETE", "INCOMPLETE"}:
        source_mismatch = pcb_mapped_source_mismatch(
            coverage,
            source_hashes=source_hashes,
            current_netlist_sha256=netlist_sha256,
        )
        if source_mismatch is not None:
            return PcbDecouplingCoverageReport(
                status="BLOCKED",
                mode=mode,
                map_sha256=map_digest,
                issue=f"Decoupling coverage differs from the current {source_mismatch}",
            )
    return coverage.model_copy(update={"mode": mode})


def normalize_pcb_input_coverage_policy(
    policy: DesignLintPolicy,
    *,
    source_hashes: SourceHashInventory,
    netlist_sha256: str | None,
    inputs: PcbInputCoverageInputs,
    policy_indexes: DesignLintPolicyIndexes | None = None,
) -> PcbInputCoveragePolicyState:
    """Apply map modes and source freshness to PCB geometry coverage reports."""
    pcb_signal_path_coverage = inputs.signal_path
    pcb_keepout_coverage = inputs.keepout
    pcb_rf_module_antenna_coverage = inputs.rf_antenna
    pcb_touch_pad_clearance_coverage = inputs.touch_pad_clearance
    pcb_thermal_via_coverage = inputs.thermal_via
    overrides = policy_indexes_for(policy, policy_indexes).rule_overrides
    decoupling_map = policy.pcb_decoupling_map
    decoupling_override = overrides.get("pcb.decoupling_proximity")
    decoupling_mode: Literal["review", "block", "off"] = (
        "review" if decoupling_override is None else decoupling_override.mode
    )
    decoupling_map_sha256 = map_sha256(decoupling_map) if decoupling_map is not None else None
    decoupling_coverage = _normalize_pcb_decoupling_coverage(
        inputs.decoupling,
        has_map=decoupling_map is not None,
        map_digest=decoupling_map_sha256,
        mode=decoupling_mode,
        source_hashes=source_hashes,
        netlist_sha256=netlist_sha256,
    )
    signal_path_map = policy.pcb_signal_path_rule_map

    signal_path_override = overrides.get("pcb.signal_path_rule_coverage")

    signal_path_mode: Literal["review", "block", "off"] = (
        "review" if signal_path_override is None else signal_path_override.mode
    )

    signal_path_map_sha256 = (
        hashlib.sha256(signal_path_map.model_dump_json().encode("utf-8")).hexdigest()
        if signal_path_map is not None
        else None
    )

    if signal_path_mode == "off":
        pcb_signal_path_coverage = PcbSignalPathRuleCoverageReport(
            status="DISABLED", mode="off", map_sha256=signal_path_map_sha256
        )
    elif (
        signal_path_map is None
        and pcb_signal_path_coverage is not None
        and pcb_signal_path_coverage.status in {"COMPLETE", "INCOMPLETE"}
    ):
        pcb_signal_path_coverage = PcbSignalPathRuleCoverageReport(
            status="BLOCKED", issue="Signal-path coverage has no current project-authored map"
        )
    elif signal_path_map is None:
        pcb_signal_path_coverage = pcb_signal_path_coverage or PcbSignalPathRuleCoverageReport()
    elif pcb_signal_path_coverage is None:
        pcb_signal_path_coverage = PcbSignalPathRuleCoverageReport(
            status="BLOCKED",
            mode=signal_path_mode,
            map_sha256=signal_path_map_sha256,
            issue="Source-bound native PCB and DRC evidence was not supplied for the signal-path map",
        )
    elif pcb_signal_path_coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        pcb_signal_path_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and pcb_signal_path_coverage.map_sha256 != signal_path_map_sha256
    ):
        pcb_signal_path_coverage = PcbSignalPathRuleCoverageReport(
            status="BLOCKED",
            mode=signal_path_mode,
            map_sha256=signal_path_map_sha256,
            issue="Signal-path coverage does not bind the current project-authored map",
        )
    elif pcb_signal_path_coverage.status in {"COMPLETE", "INCOMPLETE"} and not (
        drc_coverage_matches_sources(pcb_signal_path_coverage, source_hashes)
    ):
        pcb_signal_path_coverage = PcbSignalPathRuleCoverageReport(
            status="BLOCKED",
            mode=signal_path_mode,
            map_sha256=signal_path_map_sha256,
            issue="Signal-path coverage differs from the current native source inventory",
        )
    else:
        pcb_signal_path_coverage = pcb_signal_path_coverage.model_copy(
            update={"mode": signal_path_mode}
        )

    keepout_map = policy.pcb_keepout_map

    keepout_override = overrides.get("pcb.keepout_intent_coverage")

    keepout_mode: Literal["review", "block", "off"] = (
        "review" if keepout_override is None else keepout_override.mode
    )

    keepout_map_sha256 = (
        hashlib.sha256(keepout_map.model_dump_json().encode("utf-8")).hexdigest()
        if keepout_map is not None
        else None
    )

    if keepout_mode == "off":
        pcb_keepout_coverage = PcbKeepoutCoverageReport(
            status="DISABLED", mode="off", map_sha256=keepout_map_sha256
        )
    elif (
        keepout_map is None
        and pcb_keepout_coverage is not None
        and pcb_keepout_coverage.status in {"COMPLETE", "INCOMPLETE"}
    ):
        pcb_keepout_coverage = PcbKeepoutCoverageReport(
            status="BLOCKED", issue="Keepout coverage has no current project-authored map"
        )
    elif keepout_map is None:
        pcb_keepout_coverage = pcb_keepout_coverage or PcbKeepoutCoverageReport()
    elif pcb_keepout_coverage is None:
        pcb_keepout_coverage = PcbKeepoutCoverageReport(
            status="BLOCKED",
            mode=keepout_mode,
            map_sha256=keepout_map_sha256,
            issue="Source-bound native PCB geometry was not supplied for the keepout map",
        )
    elif pcb_keepout_coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        pcb_keepout_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and pcb_keepout_coverage.map_sha256 != keepout_map_sha256
    ):
        pcb_keepout_coverage = PcbKeepoutCoverageReport(
            status="BLOCKED",
            mode=keepout_mode,
            map_sha256=keepout_map_sha256,
            issue="Keepout coverage does not bind the current project-authored map",
        )
    elif (
        pcb_keepout_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and (
            source_mismatch := pcb_mapped_source_mismatch(
                pcb_keepout_coverage,
                source_hashes=source_hashes,
                current_netlist_sha256=netlist_sha256,
            )
        )
        is not None
    ):
        pcb_keepout_coverage = PcbKeepoutCoverageReport(
            status="BLOCKED",
            mode=keepout_mode,
            map_sha256=keepout_map_sha256,
            issue=f"Keepout coverage differs from the current {source_mismatch}",
        )
    else:
        pcb_keepout_coverage = pcb_keepout_coverage.model_copy(update={"mode": keepout_mode})

    rf_antenna_map = policy.pcb_rf_module_antenna_map

    rf_antenna_override = overrides.get("pcb.rf_module_antenna_keepout_coverage")

    rf_antenna_mode: Literal["review", "block", "off"] = (
        "review" if rf_antenna_override is None else rf_antenna_override.mode
    )

    rf_antenna_map_sha256 = (
        hashlib.sha256(rf_antenna_map.model_dump_json().encode("utf-8")).hexdigest()
        if rf_antenna_map is not None
        else None
    )

    if rf_antenna_mode == "off":
        pcb_rf_module_antenna_coverage = PcbRfModuleAntennaCoverageReport(
            status="DISABLED", mode="off", map_sha256=rf_antenna_map_sha256
        )
    elif (
        rf_antenna_map is None
        and pcb_rf_module_antenna_coverage is not None
        and pcb_rf_module_antenna_coverage.status in {"COMPLETE", "INCOMPLETE"}
    ):
        pcb_rf_module_antenna_coverage = PcbRfModuleAntennaCoverageReport(
            status="BLOCKED", issue="RF module coverage has no current project-authored map"
        )
    elif rf_antenna_map is None:
        pcb_rf_module_antenna_coverage = (
            pcb_rf_module_antenna_coverage or PcbRfModuleAntennaCoverageReport()
        )
    elif pcb_rf_module_antenna_coverage is None:
        pcb_rf_module_antenna_coverage = PcbRfModuleAntennaCoverageReport(
            status="BLOCKED",
            mode=rf_antenna_mode,
            map_sha256=rf_antenna_map_sha256,
            issue="Source-bound native PCB geometry was not supplied for the RF module map",
        )
    elif pcb_rf_module_antenna_coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        pcb_rf_module_antenna_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and pcb_rf_module_antenna_coverage.map_sha256 != rf_antenna_map_sha256
    ):
        pcb_rf_module_antenna_coverage = PcbRfModuleAntennaCoverageReport(
            status="BLOCKED",
            mode=rf_antenna_mode,
            map_sha256=rf_antenna_map_sha256,
            issue="RF module coverage does not bind the current project-authored map",
        )
    elif (
        pcb_rf_module_antenna_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and (
            source_mismatch := pcb_mapped_source_mismatch(
                pcb_rf_module_antenna_coverage,
                source_hashes=source_hashes,
                current_netlist_sha256=netlist_sha256,
            )
        )
        is not None
    ):
        pcb_rf_module_antenna_coverage = PcbRfModuleAntennaCoverageReport(
            status="BLOCKED",
            mode=rf_antenna_mode,
            map_sha256=rf_antenna_map_sha256,
            issue=f"RF module coverage differs from the current {source_mismatch}",
        )
    else:
        pcb_rf_module_antenna_coverage = pcb_rf_module_antenna_coverage.model_copy(
            update={"mode": rf_antenna_mode}
        )
    touch_pad_clearance_map = policy.pcb_touch_pad_clearance_map
    touch_pad_clearance_override = overrides.get("pcb.touch_pad_reference_clearance")
    touch_pad_clearance_mode: Literal["review", "block", "off"] = (
        "review" if touch_pad_clearance_override is None else touch_pad_clearance_override.mode
    )
    touch_pad_clearance_map_sha256 = (
        hashlib.sha256(touch_pad_clearance_map.model_dump_json().encode("utf-8")).hexdigest()
        if touch_pad_clearance_map is not None
        else None
    )
    if touch_pad_clearance_mode == "off":
        pcb_touch_pad_clearance_coverage = PcbTouchPadClearanceCoverageReport(
            status="DISABLED",
            mode="off",
            map_sha256=touch_pad_clearance_map_sha256,
        )
    elif (
        touch_pad_clearance_map is None
        and pcb_touch_pad_clearance_coverage is not None
        and pcb_touch_pad_clearance_coverage.status in {"COMPLETE", "INCOMPLETE"}
    ):
        pcb_touch_pad_clearance_coverage = PcbTouchPadClearanceCoverageReport(
            status="BLOCKED", issue="Touch-pad coverage has no current project-authored map"
        )
    elif touch_pad_clearance_map is None:
        pcb_touch_pad_clearance_coverage = (
            pcb_touch_pad_clearance_coverage or PcbTouchPadClearanceCoverageReport()
        )
    elif pcb_touch_pad_clearance_coverage is None:
        pcb_touch_pad_clearance_coverage = PcbTouchPadClearanceCoverageReport(
            status="BLOCKED",
            mode=touch_pad_clearance_mode,
            map_sha256=touch_pad_clearance_map_sha256,
            issue="Source-bound native PCB geometry was not supplied for the touch-pad clearance map",
        )
    elif pcb_touch_pad_clearance_coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        pcb_touch_pad_clearance_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and pcb_touch_pad_clearance_coverage.map_sha256 != touch_pad_clearance_map_sha256
    ):
        pcb_touch_pad_clearance_coverage = PcbTouchPadClearanceCoverageReport(
            status="BLOCKED",
            mode=touch_pad_clearance_mode,
            map_sha256=touch_pad_clearance_map_sha256,
            issue="Touch-pad clearance coverage does not bind the current project-authored map",
        )
    elif (
        pcb_touch_pad_clearance_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and (
            source_mismatch := pcb_mapped_source_mismatch(
                pcb_touch_pad_clearance_coverage,
                source_hashes=source_hashes,
                current_netlist_sha256=netlist_sha256,
            )
        )
        is not None
    ):
        pcb_touch_pad_clearance_coverage = PcbTouchPadClearanceCoverageReport(
            status="BLOCKED",
            mode=touch_pad_clearance_mode,
            map_sha256=touch_pad_clearance_map_sha256,
            issue=f"Touch-pad clearance differs from the current {source_mismatch}",
        )
    else:
        pcb_touch_pad_clearance_coverage = pcb_touch_pad_clearance_coverage.model_copy(
            update={"mode": touch_pad_clearance_mode}
        )
    thermal_via_map = policy.pcb_thermal_via_map
    thermal_via_override = overrides.get("pcb.thermal_via_coverage")
    thermal_via_mode: Literal["review", "block", "off"] = (
        "review" if thermal_via_override is None else thermal_via_override.mode
    )
    thermal_via_map_digest = pcb_thermal_via_map_sha256(thermal_via_map)
    if thermal_via_mode == "off":
        pcb_thermal_via_coverage = PcbThermalViaCoverageReport(
            status="DISABLED", mode="off", map_sha256=thermal_via_map_digest
        )
    elif (
        thermal_via_map is None
        and pcb_thermal_via_coverage is not None
        and pcb_thermal_via_coverage.status in {"COMPLETE", "INCOMPLETE"}
    ):
        pcb_thermal_via_coverage = PcbThermalViaCoverageReport(
            status="BLOCKED", issue="Thermal-via coverage has no current project-authored map"
        )
    elif thermal_via_map is None:
        pcb_thermal_via_coverage = pcb_thermal_via_coverage or PcbThermalViaCoverageReport()
    elif pcb_thermal_via_coverage is None:
        pcb_thermal_via_coverage = PcbThermalViaCoverageReport(
            status="BLOCKED",
            mode=thermal_via_mode,
            map_sha256=thermal_via_map_digest,
            issue="Source-bound native PCB geometry was not supplied for the thermal-via map",
        )
    elif pcb_thermal_via_coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        pcb_thermal_via_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and pcb_thermal_via_coverage.map_sha256 != thermal_via_map_digest
    ):
        pcb_thermal_via_coverage = PcbThermalViaCoverageReport(
            status="BLOCKED",
            mode=thermal_via_mode,
            map_sha256=thermal_via_map_digest,
            issue="Thermal-via coverage does not bind the current project-authored map",
        )
    elif (
        pcb_thermal_via_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and (
            source_mismatch := pcb_mapped_source_mismatch(
                pcb_thermal_via_coverage,
                source_hashes=source_hashes,
                current_netlist_sha256=netlist_sha256,
            )
        )
        is not None
    ):
        pcb_thermal_via_coverage = PcbThermalViaCoverageReport(
            status="BLOCKED",
            mode=thermal_via_mode,
            map_sha256=thermal_via_map_digest,
            issue=f"Thermal-via coverage differs from the current {source_mismatch}",
        )
    else:
        pcb_thermal_via_coverage = pcb_thermal_via_coverage.model_copy(
            update={"mode": thermal_via_mode}
        )
    return PcbInputCoveragePolicyState(
        decoupling=decoupling_coverage,
        signal_path=pcb_signal_path_coverage,
        keepout=pcb_keepout_coverage,
        rf_antenna=pcb_rf_module_antenna_coverage,
        touch_pad_clearance=pcb_touch_pad_clearance_coverage,
        thermal_via=pcb_thermal_via_coverage,
    )
