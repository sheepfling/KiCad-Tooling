"""Coordinate source-bound schematic and PCB candidate scans for project lint."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .contract_coach_models import ContractCoachReport
from .design_lint_pcb_dru_candidates import (
    collect_pcb_dru_candidates,
    collect_pcb_native_drc_candidates,
)
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_schematic_source_candidates import collect_schematic_source_candidates
from .design_lint_types import Candidate
from .pcb_differential_pair_unmapped_scan import scan_unmapped_differential_pair_rules
from .pcb_drc_exact_net_scope_scan import scan_unmatched_exact_net_drc_scopes
from .pcb_duplicate_pad_net_conflicts import duplicate_pad_net_conflict_candidates
from .pcb_footprint_path_integrity import pcb_footprint_path_trailing_separator_candidates
from .pcb_named_return_track_width_coverage import named_return_net_track_width_map_candidates
from .pcb_named_supply_track_width_coverage import named_supply_net_track_width_map_candidates
from .pcb_object_uuid_integrity import duplicate_pcb_object_uuid_candidates
from .pcb_power_pin_track_width_coverage import power_pin_net_track_width_map_candidates
from .pcb_signal_path_unmapped_rule_scan import scan_unmapped_signal_path_native_rules
from .pcb_solder_mask_web_coverage import (
    solder_mask_web_requirement_candidates,
    solder_mask_web_requirement_unconfigured_candidates,
)
from .pcb_switching_loop_map_coverage import switching_regulator_loop_map_candidates
from .pcb_track_angle import track_angle_rule_coverage_candidates
from .pcb_track_width_rule_coverage import track_width_rule_scope_candidates
from .pcb_unassigned_copper_pad import unassigned_copper_pad_candidates
from .project_models import ProjectConfig


@dataclass(frozen=True, slots=True)
class ProjectSourceCandidates:
    """Source candidate groups assembled before typed lint evaluation."""

    pcb_dru_rule_candidates: tuple[Candidate, ...]
    pcb_native_drc_candidates: tuple[Candidate, ...]
    schematic_source_candidates: tuple[Candidate, ...]
    pcb_source_candidates: tuple[Candidate, ...]


def collect_project_source_candidates(
    root: Path,
    config: ProjectConfig,
    policy: DesignLintPolicy,
    coach: ContractCoachReport,
    native_summary: Path,
) -> ProjectSourceCandidates:
    """Collect policy and source-bound schematic/PCB candidates in stable order."""
    observed = coach.observed
    netlist_sha256 = coach.netlist_sha256
    if observed is None or netlist_sha256 is None:
        raise ValueError("Project source candidate scans require an observed netlist and digest")

    pcb_dru_rule_candidates = collect_pcb_dru_candidates(
        root,
        config,
        policy,
        coach.source_hashes,
        native_summary,
    )
    pcb_dru_rule_candidates = (
        *pcb_dru_rule_candidates,
        *track_angle_rule_coverage_candidates(
            root,
            config,
            policy,
            coach.source_hashes,
            native_summary,
        ),
        *track_width_rule_scope_candidates(
            root,
            config,
            policy,
            coach.source_hashes,
            native_summary,
        ),
        *scan_unmapped_signal_path_native_rules(
            root,
            config,
            policy,
            coach.source_hashes,
            native_summary,
            observed.nets,
            netlist_sha256,
        ),
        *scan_unmapped_differential_pair_rules(
            root,
            config,
            policy,
            coach.source_hashes,
            native_summary,
        ),
        *scan_unmatched_exact_net_drc_scopes(
            root,
            config,
            policy,
            coach.source_hashes,
            native_summary,
        ),
    )
    pcb_native_drc_candidates = collect_pcb_native_drc_candidates(
        root,
        config,
        coach.source_hashes,
        native_summary,
    )
    schematic_source_candidates = collect_schematic_source_candidates(
        root,
        config,
        coach.source_hashes,
    )
    pcb_source_candidates = (
        *power_pin_net_track_width_map_candidates(
            observed,
            coach.project_kind,
            policy.pcb_track_width_map,
            netlist_sha256,
        ),
        *named_supply_net_track_width_map_candidates(
            observed,
            coach.project_kind,
            policy.pcb_track_width_map,
            netlist_sha256,
        ),
        *named_return_net_track_width_map_candidates(
            observed,
            coach.project_kind,
            policy.pcb_track_width_map,
            netlist_sha256,
        ),
        *solder_mask_web_requirement_candidates(
            root,
            config,
            policy,
            coach.source_hashes,
        ),
        *solder_mask_web_requirement_unconfigured_candidates(
            root,
            config,
            policy,
            coach.source_hashes,
        ),
        *switching_regulator_loop_map_candidates(
            observed,
            coach.project_kind,
            policy.pcb_switching_loop_map,
            netlist_sha256,
        ),
        *duplicate_pcb_object_uuid_candidates(root, config, coach.source_hashes),
        *pcb_footprint_path_trailing_separator_candidates(root, config, coach.source_hashes),
        *unassigned_copper_pad_candidates(
            root,
            config,
            coach.source_hashes,
            observed,
        ),
        *duplicate_pad_net_conflict_candidates(
            root,
            config,
            coach.source_hashes,
            observed,
        ),
    )
    return ProjectSourceCandidates(
        pcb_dru_rule_candidates=pcb_dru_rule_candidates,
        pcb_native_drc_candidates=pcb_native_drc_candidates,
        schematic_source_candidates=schematic_source_candidates,
        pcb_source_candidates=pcb_source_candidates,
    )
