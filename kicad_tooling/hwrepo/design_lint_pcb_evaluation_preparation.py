"""Prepare source-bound PCB coverage for the shared design-lint candidate scan."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .design_lint_pcb_component_inventory_policy import (
    bind_component_inventory_source_identity,
    bind_required_fitted_reference_map,
)
from .design_lint_pcb_component_inventory_scan import resolve_pcb_component_inventory_modes
from .design_lint_pcb_coverage_policy import (
    PcbMappedCoverageInputs,
    PcbMappedCoveragePolicyState,
    normalize_pcb_mapped_coverage_policy,
)
from .design_lint_pcb_geometry_coverage_policy import (
    PcbInputCoverageInputs,
    PcbInputCoveragePolicyState,
    normalize_pcb_input_coverage_policy,
)
from .design_lint_pcb_inputs import (
    PcbCandidateInputs,
    PcbMeasurementCandidateInputs,
    PcbRequirementCandidateInputs,
    PcbThermalViaCandidateInputs,
)
from .design_lint_policy_indexes import DesignLintPolicyIndexes
from .design_lint_policy_models import DesignLintPolicy
from .design_lint_types import Candidate
from .model_primitives import Digest
from .pcb_component_inventory_models import PcbComponentInventoryCoverageReport
from .pcb_drc_models import PcbDifferentialPairRuleCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .project_models import ProjectKind
from .source_state_models import SourceHashInventory, freeze_path_digest_inventory


@dataclass(frozen=True, slots=True)
class DesignLintPcbEvaluationPreparationRequest:
    """Typed PCB inputs admitted from the wider design-lint evaluation request."""

    policy: DesignLintPolicy
    policy_indexes: DesignLintPolicyIndexes
    project_kind: ProjectKind | None
    source_hashes: SourceHashInventory
    netlist_sha256: Digest | None
    input_coverage: PcbInputCoverageInputs
    mapped_coverage: PcbMappedCoverageInputs
    component_inventory_coverage: PcbComponentInventoryCoverageReport | None
    dru_rule_candidates: tuple[Candidate, ...] = ()
    native_drc_candidates: tuple[Candidate, ...] = ()

    def __post_init__(self) -> None:
        if self.policy_indexes.policy != self.policy:
            raise ValueError("PCB preparation indexes must belong to the supplied policy")
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        object.__setattr__(self, "dru_rule_candidates", tuple(self.dru_rule_candidates))
        object.__setattr__(self, "native_drc_candidates", tuple(self.native_drc_candidates))


@dataclass(frozen=True, slots=True)
class DesignLintPcbEvaluationPreparation:
    """Policy-resolved PCB coverage and its exact candidate-translator inputs."""

    input_coverage: PcbInputCoveragePolicyState
    mapped_coverage: PcbMappedCoveragePolicyState
    component_inventory_coverage: PcbComponentInventoryCoverageReport
    switching_loop_coverage: PcbSwitchingLoopCoverageReport
    differential_pair_coverage: PcbDifferentialPairRuleCoverageReport
    candidate_inputs: PcbCandidateInputs

    def __post_init__(self) -> None:
        measurements = self.candidate_inputs.measurements
        requirements = self.candidate_inputs.requirements
        if measurements.decoupling != self.input_coverage.decoupling:
            raise ValueError("PCB decoupling candidates must use normalized coverage")
        if measurements.thermal_via.coverage != self.input_coverage.thermal_via:
            raise ValueError("PCB thermal-via candidates must use normalized coverage")
        if measurements.protection_path != self.mapped_coverage.protection_path:
            raise ValueError("PCB protection-path candidates must use normalized coverage")
        if measurements.track_width != self.mapped_coverage.track_width:
            raise ValueError("PCB track-width candidates must use normalized coverage")
        if measurements.reference_plane != self.mapped_coverage.reference_plane:
            raise ValueError("PCB reference-plane candidates must use normalized coverage")
        if self.candidate_inputs.component_inventory != self.component_inventory_coverage:
            raise ValueError("PCB inventory candidates must use source-bound coverage")
        if requirements.switching_loop != self.switching_loop_coverage:
            raise ValueError("PCB switching-loop candidates must use resolved coverage")
        if requirements.differential_pair != self.differential_pair_coverage:
            raise ValueError("PCB differential-pair candidates must use resolved coverage")
        if requirements.signal_path != self.input_coverage.signal_path:
            raise ValueError("PCB signal-path candidates must use normalized coverage")
        if requirements.keepout != self.input_coverage.keepout:
            raise ValueError("PCB keepout candidates must use normalized coverage")
        if requirements.rf_antenna != self.input_coverage.rf_antenna:
            raise ValueError("PCB antenna candidates must use normalized coverage")
        if requirements.touch_pad_clearance != self.input_coverage.touch_pad_clearance:
            raise ValueError("PCB touch-clearance candidates must use normalized coverage")


def prepare_pcb_evaluation(
    request: DesignLintPcbEvaluationPreparationRequest,
) -> DesignLintPcbEvaluationPreparation:
    """Bind PCB policy, source identities, and candidate inputs in one theme owner."""
    input_coverage = normalize_pcb_input_coverage_policy(
        request.policy,
        source_hashes=request.source_hashes,
        netlist_sha256=request.netlist_sha256,
        inputs=request.input_coverage,
        policy_indexes=request.policy_indexes,
    )
    mapped_coverage = normalize_pcb_mapped_coverage_policy(
        request.policy,
        source_hashes=request.source_hashes,
        netlist_sha256=request.netlist_sha256,
        inputs=request.mapped_coverage,
        policy_indexes=request.policy_indexes,
    )
    inventory_modes = resolve_pcb_component_inventory_modes(
        request.policy,
        policy_indexes=request.policy_indexes,
    )
    component_inventory_coverage = bind_component_inventory_source_identity(
        request.component_inventory_coverage,
        netlist_sha256=request.netlist_sha256,
        source_hashes=request.source_hashes,
    )
    component_inventory_coverage = bind_required_fitted_reference_map(
        component_inventory_coverage,
        requirements=request.policy.pcb_required_fitted_reference_map,
        mode=inventory_modes.required_fitted_reference,
    )
    switching_loop_coverage = _switching_loop_coverage(mapped_coverage)
    differential_pair_coverage = _differential_pair_coverage(request.policy, mapped_coverage)
    candidate_inputs = PcbCandidateInputs(
        component_inventory=component_inventory_coverage,
        measurements=PcbMeasurementCandidateInputs(
            decoupling=input_coverage.decoupling,
            protection_path=mapped_coverage.protection_path,
            track_width=mapped_coverage.track_width,
            reference_plane=mapped_coverage.reference_plane,
            thermal_via=PcbThermalViaCandidateInputs(
                coverage=input_coverage.thermal_via,
                authored_map=request.policy.pcb_thermal_via_map,
            ),
        ),
        requirements=PcbRequirementCandidateInputs(
            switching_loop=switching_loop_coverage,
            differential_pair=differential_pair_coverage,
            signal_path=input_coverage.signal_path,
            keepout=input_coverage.keepout,
            rf_antenna=input_coverage.rf_antenna,
            touch_pad_clearance=input_coverage.touch_pad_clearance,
        ),
        is_pcb_project=request.project_kind in {ProjectKind.PCB, ProjectKind.PCB_ONLY},
        dru_rule_candidates=request.dru_rule_candidates,
        native_drc_candidates=request.native_drc_candidates,
    )
    return DesignLintPcbEvaluationPreparation(
        input_coverage=input_coverage,
        mapped_coverage=mapped_coverage,
        component_inventory_coverage=component_inventory_coverage,
        switching_loop_coverage=switching_loop_coverage,
        differential_pair_coverage=differential_pair_coverage,
        candidate_inputs=candidate_inputs,
    )


def _switching_loop_coverage(
    mapped_coverage: PcbMappedCoveragePolicyState,
) -> PcbSwitchingLoopCoverageReport:
    """Keep a configured switching-loop map visible when native geometry is absent."""
    coverage = mapped_coverage.switching_loop
    if coverage is not None:
        return coverage
    loop_map = mapped_coverage.switching_loop_map
    mode = mapped_coverage.switching_loop_mode
    if loop_map is not None and mode != "off":
        return PcbSwitchingLoopCoverageReport(
            status="BLOCKED",
            mode=mode,
            map_sha256=hashlib.sha256(loop_map.model_dump_json().encode("utf-8")).hexdigest(),
            issue="Native PCB geometry evidence was not supplied for the configured switching-loop map",
        )
    if loop_map is not None:
        return PcbSwitchingLoopCoverageReport(status="DISABLED", mode=mode)
    return PcbSwitchingLoopCoverageReport()


def _differential_pair_coverage(
    policy: DesignLintPolicy,
    mapped_coverage: PcbMappedCoveragePolicyState,
) -> PcbDifferentialPairRuleCoverageReport:
    """Keep source-bound native DRC requirements explicit in candidate inputs."""
    coverage = mapped_coverage.differential_pair
    if coverage is not None:
        return coverage
    pair_map = mapped_coverage.differential_pair_map
    pair_mode = mapped_coverage.differential_pair_mode
    if pair_map is None:
        return PcbDifferentialPairRuleCoverageReport()
    if pair_mode == "off":
        return PcbDifferentialPairRuleCoverageReport(
            status="DISABLED",
            mode=pair_mode,
            map_sha256=mapped_coverage.differential_pair_map_sha256,
        )
    return PcbDifferentialPairRuleCoverageReport(
        status="BLOCKED",
        mode=pair_mode,
        map_sha256=mapped_coverage.differential_pair_map_sha256,
        issue="Source-bound native DRC rule evidence was not supplied for the configured pair map",
    )
