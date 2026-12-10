"""Translate same-identity component peer pin assignment observations."""

from __future__ import annotations

from collections.abc import Mapping

from .component_named_power_input_candidates import named_power_input_peer_candidate
from .component_peer_pin_all_open import all_open_generic_component_peer_pin_candidates
from .component_peer_pin_candidate_types import (
    ComponentPeerCandidateInputs,
    ComponentPeerCandidateResult,
    ComponentPeerPinFindingCounts,
)
from .component_peer_pin_findings import component_peer_power_pin_assignment_divergences
from .component_peer_pin_mixed_open import mixed_open_generic_component_peer_pin_candidates
from .component_peer_pin_report_candidates import unconnected_peer_pin_candidate_from_evidence
from .component_peer_pin_scan import (
    ComponentPeerPinAssignmentScans,
    PeerPinAssignmentOutlier,
    PeerPinAssignmentScan,
)
from .design_lint_component_peer_candidate_evidence import (
    GenericPowerInputDivergenceEvidence,
    NamedPowerInputAllOpenEvidence,
    NamedPowerInputDivergenceEvidence,
    NamedPowerInputOpenEvidence,
    PeerPinFunctionEvidence,
    PeerPowerPinDivergenceCandidate,
    PeerPowerPinDivergenceEvidence,
    PeerUnconnectedPinEvidence,
    PeerUnconnectedPinKind,
    generic_peer_pin_assignment_outlier_candidate,
    generic_power_input_assignment_divergence_candidate,
)
from .design_lint_types import Candidate
from .netlist_contract_models import NetlistContract


def component_peer_candidates(
    observed: NetlistContract,
    *,
    peer_pin_scans: ComponentPeerPinAssignmentScans,
    reviewed_connector_references: tuple[str, ...] = (),
    control_pin_keys: frozenset[str] = frozenset(),
) -> tuple[Candidate, ...]:
    """Preserve the keyword-based candidate interface for direct callers."""
    return scan_component_peer_candidates(
        ComponentPeerCandidateInputs(
            observed=observed,
            peer_pin_scans=peer_pin_scans,
            reviewed_connector_references=reviewed_connector_references,
            control_pin_keys=control_pin_keys,
        )
    ).candidates


def scan_component_peer_candidates(
    inputs: ComponentPeerCandidateInputs,
) -> ComponentPeerCandidateResult:
    """Build findings and typed counts from the component-peer theme inputs."""
    candidates = _component_peer_candidate_items(inputs)
    return ComponentPeerCandidateResult(
        candidates=candidates,
        finding_counts=ComponentPeerPinFindingCounts.from_candidates(candidates),
    )


def _component_peer_candidate_items(
    inputs: ComponentPeerCandidateInputs,
) -> tuple[Candidate, ...]:
    """Build review prompts for comparable components with divergent peer pins."""
    observed = inputs.observed
    peer_pin_scans = inputs.peer_pin_scans
    reviewed_connector_references = inputs.reviewed_connector_references
    control_pin_keys = inputs.control_pin_keys
    found: list[Candidate] = []
    functions_by_pin = {
        pin.casefold(): function for pin, function in observed.pin_functions.items()
    }
    for group in peer_pin_scans.power_input_assignment_divergence.outliers:
        source_evidence = GenericPowerInputDivergenceEvidence(
            outlier=group,
            pin_functions=tuple(
                PeerPinFunctionEvidence(
                    pin=pin,
                    function=functions_by_pin.get(pin.casefold()),
                )
                for pin in group.assignments
            ),
        )
        found.append(generic_power_input_assignment_divergence_candidate(source_evidence))

    for group in peer_pin_scans.named_power_input_assignment_divergence.outliers:
        source_evidence = NamedPowerInputDivergenceEvidence(
            outlier=group,
            pin_functions=_named_peer_pin_functions(group, functions_by_pin),
        )
        found.append(named_power_input_peer_candidate(source_evidence))

    for group in peer_pin_scans.power_input_open_assignment.outliers:
        source_evidence = NamedPowerInputOpenEvidence(
            outlier=group,
            pin_functions=_named_peer_pin_functions(group, functions_by_pin),
        )
        found.append(named_power_input_peer_candidate(source_evidence))

    for group in peer_pin_scans.named_power_input_all_open.outliers:
        source_evidence = NamedPowerInputAllOpenEvidence(
            outlier=group,
            pin_functions=_named_peer_pin_functions(group, functions_by_pin),
        )
        found.append(named_power_input_peer_candidate(source_evidence))

    for group in component_peer_power_pin_assignment_divergences(
        observed, reviewed_connector_references
    ):
        if group.peer_identity_basis == "part_id" and group.role == "ground/return":
            message = (
                "The same recognized return pin on fitted non-connector components sharing this "
                "native PART_ID across distinct symbols is assigned to different nets. Review "
                "whether the domains are intentionally separate or a return connection is missing; "
                "matching part identity and pin metadata do not prove the nets should be common."
            )
        elif group.peer_identity_basis == "part_id":
            message = (
                "The same recognized supply pin on fitted non-connector components sharing this "
                "native PART_ID across distinct symbols is assigned to different nets. Review "
                "whether the separate rails are intentional or a supply connection is missing; "
                "matching part identity and pin metadata do not prove the nets should be common."
            )
        elif group.role == "ground/return":
            message = (
                "The same recognized return pin on fitted non-connector components with this exact "
                "symbol is assigned to different nets. Review whether the domains are intentionally "
                "separate or a return connection is missing; matching symbol pins do not prove the "
                "nets should be common."
            )
        else:
            message = (
                "The same recognized supply pin on fitted non-connector components with this exact "
                "symbol is assigned to different nets. Review whether the separate rails are "
                "intentional or a supply connection is missing; matching symbol pins do not prove "
                "the nets should be common."
            )
        subject_identity = (
            group.peer_identity if group.peer_identity_basis == "part_id" else group.symbol
        )
        source_evidence = PeerPowerPinDivergenceEvidence(divergence=group)
        found.append(
            PeerPowerPinDivergenceCandidate.from_source_evidence(
                source_evidence,
                subject=(
                    f"{subject_identity} pin {group.pin_number} ({group.function}): "
                    "peer power assignments differ"
                ),
                message=message,
            )
        )

    unconnected_scans: tuple[tuple[PeerUnconnectedPinKind, PeerPinAssignmentScan], ...] = (
        ("power_output", peer_pin_scans.power_output),
        ("signal_output", peer_pin_scans.signal_output),
        ("signal_input", peer_pin_scans.signal_input),
        ("bidirectional", peer_pin_scans.bidirectional),
    )
    for kind, scan in unconnected_scans:
        for group in scan.outliers:
            source_evidence = PeerUnconnectedPinEvidence(kind=kind, outlier=group)
            if kind == "signal_input" and any(
                pin.casefold() in control_pin_keys
                for pin, nets in group.assignments.items()
                if not nets
            ):
                # Keep recognized reset, enable, and boot inputs with their specific rule.
                continue
            found.append(unconnected_peer_pin_candidate_from_evidence(source_evidence))
    for group in peer_pin_scans.generic_assignment_outlier.outliers:
        found.append(generic_peer_pin_assignment_outlier_candidate(group))
    found.extend(
        mixed_open_generic_component_peer_pin_candidates(
            peer_pin_scans.generic_partial_open,
            observed=observed,
            declared_references=reviewed_connector_references,
        )
    )
    found.extend(
        all_open_generic_component_peer_pin_candidates(
            peer_pin_scans.generic_all_open,
            observed=observed,
            declared_references=reviewed_connector_references,
        )
    )
    return tuple(found)


def _named_peer_pin_functions(
    group: PeerPinAssignmentOutlier,
    functions_by_pin: Mapping[str, str],
) -> tuple[PeerPinFunctionEvidence, ...]:
    """Retain each matching native function using the exact assignment pin key."""
    return tuple(
        PeerPinFunctionEvidence(
            pin=pin,
            function=functions_by_pin.get(pin.casefold()),
        )
        for pin in group.assignments
    )
