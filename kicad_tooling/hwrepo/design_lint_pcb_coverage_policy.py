"""Normalize mapped PCB coverage states and source identities."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Literal

from .design_lint_pcb_thermal_via_policy import normalize_thermal_via_coverage
from .design_lint_policy_models import DesignLintPolicy
from .pcb_board_source_binding import pcb_board_source_matches
from .pcb_drc_coverage_policy import drc_severity_policy_matches, pair_coverage_inventory_matches
from .pcb_drc_map_identity import drc_map_sha256
from .pcb_drc_models import (
    PcbDifferentialPairRuleCoverageReport,
    PcbDifferentialPairRuleMap,
)
from .pcb_drc_source_evidence import drc_coverage_matches_sources
from .pcb_protection_path_models import PcbProtectionPathCoverageReport, PcbProtectionPathMap
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport, PcbReferencePlaneMap
from .pcb_reference_plane_transitions import pcb_reference_plane_transition_enabled
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport, PcbSwitchingLoopMap
from .pcb_switching_loop_policy import switching_loop_limits_match
from .pcb_thermal_via_records import (
    PcbThermalViaCoverageReport,
)
from .source_state_models import SourceHashInventory


@dataclass(frozen=True, slots=True)
class PcbMappedCoverageInputs:
    """Optional source-bound reports for authored mapped PCB checks."""

    differential_pair: PcbDifferentialPairRuleCoverageReport | None = None
    switching_loop: PcbSwitchingLoopCoverageReport | None = None
    reference_plane: PcbReferencePlaneCoverageReport | None = None
    protection_path: PcbProtectionPathCoverageReport | None = None
    thermal_via: PcbThermalViaCoverageReport | None = None


@dataclass(frozen=True, slots=True)
class PcbMappedCoveragePolicyState:
    """Coverage reports and selected modes for mapped PCB checks."""

    differential_pair: PcbDifferentialPairRuleCoverageReport | None
    switching_loop: PcbSwitchingLoopCoverageReport | None
    reference_plane: PcbReferencePlaneCoverageReport
    protection_path: PcbProtectionPathCoverageReport
    thermal_via: PcbThermalViaCoverageReport
    differential_pair_map: PcbDifferentialPairRuleMap | None
    differential_pair_mode: Literal["review", "block", "off"]
    differential_pair_map_sha256: str | None
    switching_loop_map: PcbSwitchingLoopMap | None
    switching_loop_mode: Literal["review", "block", "off"]


def normalize_pcb_mapped_coverage_policy(
    policy: DesignLintPolicy,
    *,
    source_hashes: SourceHashInventory,
    inputs: PcbMappedCoverageInputs,
) -> PcbMappedCoveragePolicyState:
    """Apply modes and map identity to the remaining PCB coverage reports."""
    pcb_differential_pair_coverage = inputs.differential_pair
    pcb_switching_loop_coverage = inputs.switching_loop
    pcb_reference_plane_coverage = inputs.reference_plane
    pcb_protection_path_coverage = inputs.protection_path
    pcb_thermal_via_coverage = normalize_thermal_via_coverage(
        policy,
        source_hashes=source_hashes,
        coverage=inputs.thermal_via,
    )
    pair_override = next(
        (
            item
            for item in policy.effective_rules
            if item.rule_id == "pcb.differential_pair_rule_coverage"
        ),
        None,
    )

    pair_mode: Literal["review", "block", "off"] = (
        "review" if pair_override is None else pair_override.mode
    )

    pair_map = policy.pcb_differential_pair_rule_map

    pair_map_sha256 = drc_map_sha256(pair_map) if pair_map is not None else None

    if pair_mode == "off":
        pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport(
            status="DISABLED",
            mode="off",
            map_sha256=pair_map_sha256,
        )
    elif (
        pair_map is None
        and pcb_differential_pair_coverage is not None
        and pcb_differential_pair_coverage.status in {"COMPLETE", "INCOMPLETE"}
    ):
        pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport(
            status="BLOCKED",
            issue="Differential-pair coverage has no current project-authored map",
        )
    elif pair_map is not None and pcb_differential_pair_coverage is None:
        pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport(
            status="BLOCKED",
            mode=pair_mode,
            map_sha256=pair_map_sha256,
            issue="Source-bound native DRC evidence was not supplied for the differential-pair map",
        )
    elif pair_map is not None and pcb_differential_pair_coverage is not None:
        if pcb_differential_pair_coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
            pcb_differential_pair_coverage.status in {"COMPLETE", "INCOMPLETE"}
            and pcb_differential_pair_coverage.map_sha256 != pair_map_sha256
        ):
            pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport(
                status="BLOCKED",
                mode=pair_mode,
                map_sha256=pair_map_sha256,
                issue="Differential-pair coverage does not bind the current project-authored map",
            )
        elif pcb_differential_pair_coverage.status in {"COMPLETE", "INCOMPLETE"} and not (
            pair_coverage_inventory_matches(pair_map, pcb_differential_pair_coverage)
        ):
            pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport(
                status="BLOCKED",
                mode=pair_mode,
                map_sha256=pair_map_sha256,
                issue="Differential-pair coverage differs from the current authored inventory",
            )
        elif pcb_differential_pair_coverage.status in {"COMPLETE", "INCOMPLETE"} and not (
            drc_severity_policy_matches(
                (
                    constraint
                    for entry in pcb_differential_pair_coverage.entries
                    for constraint in entry.constraints
                ),
                require_explicit_error=pair_map.require_explicit_error,
            )
        ):
            pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport(
                status="BLOCKED",
                mode=pair_mode,
                map_sha256=pair_map_sha256,
                issue="Differential-pair coverage does not meet the current severity policy",
            )
        elif pcb_differential_pair_coverage.status in {"COMPLETE", "INCOMPLETE"} and not (
            drc_coverage_matches_sources(pcb_differential_pair_coverage, source_hashes)
        ):
            pcb_differential_pair_coverage = PcbDifferentialPairRuleCoverageReport(
                status="BLOCKED",
                mode=pair_mode,
                map_sha256=pair_map_sha256,
                issue="Differential-pair coverage differs from the current native source inventory",
            )
        else:
            pcb_differential_pair_coverage = pcb_differential_pair_coverage.model_copy(
                update={"mode": pair_mode}
            )

    loop_override = next(
        (item for item in policy.effective_rules if item.rule_id == "pcb.switching_loop_geometry"),
        None,
    )

    loop_mode: Literal["review", "block", "off"] = (
        "review" if loop_override is None else loop_override.mode
    )

    loop_map = policy.pcb_switching_loop_map
    loop_map_sha256 = (
        hashlib.sha256(loop_map.model_dump_json().encode("utf-8")).hexdigest()
        if loop_map is not None
        else None
    )

    if loop_mode == "off":
        pcb_switching_loop_coverage = PcbSwitchingLoopCoverageReport(
            status="DISABLED",
            mode="off",
            map_sha256=loop_map_sha256,
        )
    elif (
        loop_map is None
        and pcb_switching_loop_coverage is not None
        and (pcb_switching_loop_coverage.status in {"COMPLETE", "INCOMPLETE"})
    ):
        pcb_switching_loop_coverage = PcbSwitchingLoopCoverageReport(
            status="BLOCKED",
            issue="Switching-loop coverage has no current project-authored map",
        )
    elif loop_map is None:
        pcb_switching_loop_coverage = (
            pcb_switching_loop_coverage or PcbSwitchingLoopCoverageReport()
        )
    elif pcb_switching_loop_coverage is None:
        pcb_switching_loop_coverage = PcbSwitchingLoopCoverageReport(
            status="BLOCKED",
            mode=loop_mode,
            map_sha256=loop_map_sha256,
            issue="Source-bound native PCB geometry was not supplied for the switching-loop map",
        )
    elif pcb_switching_loop_coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        pcb_switching_loop_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and pcb_switching_loop_coverage.map_sha256 != loop_map_sha256
    ):
        pcb_switching_loop_coverage = PcbSwitchingLoopCoverageReport(
            status="BLOCKED",
            mode=loop_mode,
            map_sha256=loop_map_sha256,
            issue="Switching-loop coverage does not bind the current project-authored map",
        )
    elif pcb_switching_loop_coverage.status in {
        "COMPLETE",
        "INCOMPLETE",
    } and not switching_loop_limits_match(loop_map, pcb_switching_loop_coverage):
        pcb_switching_loop_coverage = PcbSwitchingLoopCoverageReport(
            status="BLOCKED",
            mode=loop_mode,
            map_sha256=loop_map_sha256,
            issue="Switching-loop report limits differ from the current project-authored map",
        )
    elif pcb_switching_loop_coverage.status in {"COMPLETE", "INCOMPLETE"} and not (
        pcb_board_source_matches(
            pcb_switching_loop_coverage.board_path,
            pcb_switching_loop_coverage.board_sha256,
            source_hashes,
        )
    ):
        pcb_switching_loop_coverage = PcbSwitchingLoopCoverageReport(
            status="BLOCKED",
            mode=loop_mode,
            map_sha256=loop_map_sha256,
            issue="Switching-loop coverage differs from the current PCB source",
        )
    else:
        pcb_switching_loop_coverage = pcb_switching_loop_coverage.model_copy(
            update={"mode": loop_mode}
        )

    reference_plane_map: PcbReferencePlaneMap | None = policy.pcb_reference_plane_map

    reference_plane_override = next(
        (item for item in policy.effective_rules if item.rule_id == "pcb.reference_plane_coverage"),
        None,
    )

    reference_plane_mode: Literal["review", "block", "off"] = (
        "review" if reference_plane_override is None else reference_plane_override.mode
    )
    reference_plane_transition_override = next(
        (
            item
            for item in policy.effective_rules
            if item.rule_id == "pcb.reference_plane_net_transition"
        ),
        None,
    )
    reference_plane_transition_mode: Literal["review", "block", "off"] = (
        "review"
        if reference_plane_transition_override is None
        else reference_plane_transition_override.mode
    )
    reference_plane_transition_configured = pcb_reference_plane_transition_enabled(
        reference_plane_map, reference_plane_transition_mode
    )

    reference_plane_map_sha256 = (
        hashlib.sha256(reference_plane_map.model_dump_json().encode("utf-8")).hexdigest()
        if reference_plane_map is not None
        else None
    )

    if reference_plane_mode == "off" and not reference_plane_transition_configured:
        pcb_reference_plane_coverage = PcbReferencePlaneCoverageReport(
            status="DISABLED", mode="off", map_sha256=reference_plane_map_sha256
        )
    elif (
        reference_plane_map is None
        and pcb_reference_plane_coverage is not None
        and (pcb_reference_plane_coverage.status in {"COMPLETE", "INCOMPLETE"})
    ):
        pcb_reference_plane_coverage = PcbReferencePlaneCoverageReport(
            status="BLOCKED", issue="Reference-plane coverage has no current project-authored map"
        )
    elif reference_plane_map is None:
        pcb_reference_plane_coverage = (
            pcb_reference_plane_coverage or PcbReferencePlaneCoverageReport()
        )
    elif pcb_reference_plane_coverage is None:
        pcb_reference_plane_coverage = PcbReferencePlaneCoverageReport(
            status="BLOCKED",
            mode=reference_plane_mode,
            map_sha256=reference_plane_map_sha256,
            issue="Source-bound native PCB geometry was not supplied for the reference-plane map",
        )
    elif pcb_reference_plane_coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        pcb_reference_plane_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and pcb_reference_plane_coverage.map_sha256 != reference_plane_map_sha256
    ):
        pcb_reference_plane_coverage = PcbReferencePlaneCoverageReport(
            status="BLOCKED",
            mode=reference_plane_mode,
            map_sha256=reference_plane_map_sha256,
            issue="Reference-plane coverage does not bind the current project-authored map",
        )
    elif pcb_reference_plane_coverage.status in {"COMPLETE", "INCOMPLETE"} and not (
        pcb_board_source_matches(
            pcb_reference_plane_coverage.board_path,
            pcb_reference_plane_coverage.board_sha256,
            source_hashes,
        )
    ):
        pcb_reference_plane_coverage = PcbReferencePlaneCoverageReport(
            status="BLOCKED",
            mode=reference_plane_mode,
            map_sha256=reference_plane_map_sha256,
            issue="Reference-plane coverage differs from the current PCB source",
        )
    else:
        pcb_reference_plane_coverage = pcb_reference_plane_coverage.model_copy(
            update={"mode": reference_plane_mode}
        )

    protection_path_map: PcbProtectionPathMap | None = policy.pcb_protection_path_map

    protection_path_override = next(
        (item for item in policy.effective_rules if item.rule_id == "pcb.protection_entry_path"),
        None,
    )

    protection_path_mode: Literal["review", "block", "off"] = (
        "review" if protection_path_override is None else protection_path_override.mode
    )

    protection_path_map_sha256 = (
        hashlib.sha256(protection_path_map.model_dump_json().encode("utf-8")).hexdigest()
        if protection_path_map is not None
        else None
    )

    if protection_path_mode == "off":
        pcb_protection_path_coverage = PcbProtectionPathCoverageReport(
            status="DISABLED", mode="off", map_sha256=protection_path_map_sha256
        )
    elif (
        protection_path_map is None
        and pcb_protection_path_coverage is not None
        and (pcb_protection_path_coverage.status in {"COMPLETE", "INCOMPLETE"})
    ):
        pcb_protection_path_coverage = PcbProtectionPathCoverageReport(
            status="BLOCKED", issue="Protection-path coverage has no current project-authored map"
        )
    elif protection_path_map is None:
        pcb_protection_path_coverage = (
            pcb_protection_path_coverage or PcbProtectionPathCoverageReport()
        )
    elif pcb_protection_path_coverage is None:
        pcb_protection_path_coverage = PcbProtectionPathCoverageReport(
            status="BLOCKED",
            mode=protection_path_mode,
            map_sha256=protection_path_map_sha256,
            issue="Source-bound native PCB geometry was not supplied for the protection path map",
        )
    elif pcb_protection_path_coverage.status in {"NOT_REQUESTED", "DISABLED"} or (
        pcb_protection_path_coverage.status in {"COMPLETE", "INCOMPLETE"}
        and pcb_protection_path_coverage.map_sha256 != protection_path_map_sha256
    ):
        pcb_protection_path_coverage = PcbProtectionPathCoverageReport(
            status="BLOCKED",
            mode=protection_path_mode,
            map_sha256=protection_path_map_sha256,
            issue="Protection-path coverage does not bind the current project-authored map",
        )
    elif pcb_protection_path_coverage.status in {"COMPLETE", "INCOMPLETE"} and not (
        pcb_board_source_matches(
            pcb_protection_path_coverage.board_path,
            pcb_protection_path_coverage.board_sha256,
            source_hashes,
        )
    ):
        pcb_protection_path_coverage = PcbProtectionPathCoverageReport(
            status="BLOCKED",
            mode=protection_path_mode,
            map_sha256=protection_path_map_sha256,
            issue="Protection-path coverage differs from the current PCB source",
        )
    else:
        pcb_protection_path_coverage = pcb_protection_path_coverage.model_copy(
            update={"mode": protection_path_mode}
        )
    return PcbMappedCoveragePolicyState(
        differential_pair=pcb_differential_pair_coverage,
        switching_loop=pcb_switching_loop_coverage,
        reference_plane=pcb_reference_plane_coverage,
        protection_path=pcb_protection_path_coverage,
        thermal_via=pcb_thermal_via_coverage,
        differential_pair_map=pair_map,
        differential_pair_mode=pair_mode,
        differential_pair_map_sha256=pair_map_sha256,
        switching_loop_map=loop_map,
        switching_loop_mode=loop_mode,
    )
