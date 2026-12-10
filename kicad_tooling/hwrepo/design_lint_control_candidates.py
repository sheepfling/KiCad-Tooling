"""Translate open and insufficiently biased control-input observations."""

from __future__ import annotations

from dataclasses import dataclass

from .control_input_inventory import (
    connected_control_inputs_without_visible_rail_resistor,
    unconnected_control_inputs,
)
from .control_input_models import ControlInputBiasHeuristicCoverage
from .design_lint_control_candidate_evidence import control_candidate_from_source_evidence
from .design_lint_control_inputs import ControlCandidateInputs
from .design_lint_types import Candidate
from .electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
    electrical_contract_source_matches,
)
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class ControlCandidateResult:
    """Control findings and the pin identities used by peer deduplication."""

    candidates: tuple[Candidate, ...]
    unconnected_pin_keys: frozenset[str]


def control_candidates(
    observed: NetlistContract,
    *,
    control_input_bias_coverage: ControlInputBiasHeuristicCoverage | None = None,
    netlist_sha256: Digest | None = None,
    electrical_contract_source_identity: ElectricalContractSourceIdentity | None = None,
) -> tuple[tuple[Candidate, ...], frozenset[str]]:
    """Preserve the existing tuple interface for direct callers."""
    result = scan_control_candidates(
        ControlCandidateInputs.from_legacy_arguments(
            observed,
            control_input_bias_coverage,
            netlist_sha256=netlist_sha256,
            electrical_contract_source_identity=electrical_contract_source_identity,
        )
    )
    return result.candidates, result.unconnected_pin_keys


def scan_control_candidates(inputs: ControlCandidateInputs) -> ControlCandidateResult:
    """Build control-input findings from the theme's resolved inputs."""
    observed = inputs.observed
    found: list[Candidate] = []
    unconnected_controls = unconnected_control_inputs(
        observed,
        netlist_sha256=inputs.netlist_sha256,
    )

    control_pin_keys = {pin.pin.casefold() for pin in unconnected_controls}

    for pin in unconnected_controls:
        found.append(control_candidate_from_source_evidence(pin))

    coverage_has_current_source = electrical_contract_source_matches(
        inputs.input_bias_coverage.source_path,
        inputs.input_bias_coverage.source_sha256,
        inputs.electrical_contract_source_identity,
    )
    covered_control_nets = {
        entry.net.casefold()
        for entry in inputs.input_bias_coverage.entries
        if entry.status == "COVERED" and coverage_has_current_source
    }

    for gap in connected_control_inputs_without_visible_rail_resistor(
        observed,
        netlist_sha256=inputs.netlist_sha256,
    ):
        if gap.net.casefold() in covered_control_nets:
            continue
        found.append(control_candidate_from_source_evidence(gap))

    return ControlCandidateResult(tuple(found), frozenset(control_pin_keys))
