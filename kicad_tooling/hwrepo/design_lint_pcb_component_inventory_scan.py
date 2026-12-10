"""Capture source-bound PCB inventory and optional named-variant evidence."""

from __future__ import annotations

from pathlib import Path

from .contract_coach_models import ContractCoachReport
from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence, PcbRuleMode
from .design_lint_policy_indexes import (
    DesignLintPolicyIndexes,
    policy_indexes_for,
)
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_rule_types import DesignLintRuleId
from .discovery import ProjectConfig
from .pcb_component_inventory import (
    PcbComponentInventoryCoverageInput,
    PcbComponentInventoryRuleModes,
    PcbComponentInventorySourceIdentity,
    evaluate_component_inventory_coverage,
)
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_required_fitted_reference_models import PcbRequiredFittedReferenceMap
from .pcb_variant_population_capture import capture_variant_population


def resolve_pcb_component_inventory_modes(
    policy: DesignLintPolicy,
    *,
    policy_indexes: DesignLintPolicyIndexes | None = None,
) -> PcbComponentInventoryRuleModes:
    """Resolve defaults and explicit overrides for PCB inventory subrules."""
    policy_indexes = policy_indexes_for(policy, policy_indexes)

    def selected(rule_id: DesignLintRuleId, default: PcbRuleMode) -> PcbRuleMode:
        return policy_indexes.mode_for(rule_id, default)

    required_map = policy.pcb_required_fitted_reference_map
    required_default: PcbRuleMode = "off" if required_map is None else "block"
    required_mode = policy_indexes.mode_for("pcb.required_fitted_reference", required_default)
    return PcbComponentInventoryRuleModes(
        inventory=selected("pcb.schematic_component_inventory", "review"),
        population=selected("pcb.schematic_pcb_dnp_mismatch", "review"),
        value=selected("pcb.schematic_pcb_value_mismatch", "review"),
        pad_net=selected("pcb.schematic_pcb_pad_net_mismatch", "review"),
        board_only=selected("pcb.board_only_footprint", "off"),
        required_fitted_reference=required_mode,
    )


def scan_pcb_component_inventory(
    root: Path,
    config: ProjectConfig,
    coach: ContractCoachReport,
    evidence: PcbGeometrySourceEvidence,
    output: Path,
    *,
    rule_modes: PcbComponentInventoryRuleModes,
    required_fitted_reference_map: PcbRequiredFittedReferenceMap | None = None,
) -> PcbComponentInventoryCoverageReport:
    """Compare inventory evidence and capture named variants when enabled."""
    variant_population = (
        capture_variant_population(
            root,
            config,
            output / "variant-population",
            expected_source_hashes=coach.source_hashes,
            kicad_version=evidence.snapshot.kicad_version,
        )
        if rule_modes.population != "off"
        or rule_modes.value != "off"
        or rule_modes.required_fitted_reference != "off"
        else None
    )
    return evaluate_component_inventory_coverage(
        PcbComponentInventoryCoverageInput(
            netlist=coach.observed,
            snapshot=evidence.snapshot,
            source_identity=PcbComponentInventorySourceIdentity(
                netlist_sha256=coach.netlist_sha256,
                board_path=evidence.board_path,
                board_sha256=evidence.board_sha256,
                snapshot_path=evidence.snapshot_relative_path,
                snapshot_sha256=evidence.snapshot_sha256,
                probe_sha256=evidence.probe_sha256,
            ),
            rule_modes=rule_modes,
            required_fitted_reference_map=required_fitted_reference_map,
            variant_population=variant_population,
        )
    )
