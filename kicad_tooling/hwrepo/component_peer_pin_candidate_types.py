"""Typed component-peer candidate inputs and coverage summaries."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import assert_never

from kicad_tooling.hwrepo.design_lint_component_peer_candidate_evidence import (
    GenericPeerPinCandidate,
    GenericPowerInputDivergenceEvidence,
    NamedPowerInputAllOpenEvidence,
    NamedPowerInputDivergenceEvidence,
    NamedPowerInputOpenEvidence,
    PowerInputPeerCandidate,
    UnconnectedPeerPinCandidate,
)
from kicad_tooling.hwrepo.design_lint_component_peer_open_candidate_evidence import (
    GenericComponentPeerOpenCandidate,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate

from .component_named_power_input_report_candidates import (
    named_power_input_source_from_candidate,
)
from .component_named_power_input_report_models import NamedPowerInputPeerSource
from .component_peer_pin_models import (
    ComponentPeerPinRuleId,
    ComponentPeerUnconnectedPinSource,
    GenericPeerPinAssignmentOutlierSource,
    GenericPowerInputDivergenceSource,
)
from .component_peer_pin_open_report_candidates import (
    generic_component_peer_open_source_from_candidate,
)
from .component_peer_pin_open_report_models import ComponentPeerOpenReportSource
from .component_peer_pin_report_candidates import (
    source_from_generic_peer_outlier,
    source_from_generic_power_input_divergence,
    source_from_unconnected_peer_evidence,
)
from .component_peer_pin_scan import ComponentPeerPinAssignmentScans
from .netlist_contract_models import NetlistContract


@dataclass(frozen=True, slots=True)
class ComponentPeerCandidateInputs:
    """Native observation and cross-theme keys required for peer-pin findings."""

    observed: NetlistContract
    peer_pin_scans: ComponentPeerPinAssignmentScans
    reviewed_connector_references: tuple[str, ...]
    control_pin_keys: frozenset[str]


@dataclass(frozen=True, slots=True)
class ComponentPeerPinFindingCounts:
    """Counts of component-peer findings used by source-bound coverage."""

    power_output_unconnected: int = 0
    signal_output_unconnected: int = 0
    signal_input_unconnected: int = 0
    bidirectional_pin_unconnected: int = 0
    power_input_assignment_divergence: int = 0
    power_input_named_assignment_divergence: int = 0
    power_input_named_all_open: int = 0
    power_input_open_assignment: int = 0
    generic_peer_pin_mixed_open: int = 0
    generic_peer_pin_all_open: int = 0
    generic_peer_pin_assignment_outlier: int = 0
    power_input_assignment_divergence_sources: tuple[GenericPowerInputDivergenceSource, ...] = ()
    generic_peer_pin_assignment_outlier_sources: tuple[
        GenericPeerPinAssignmentOutlierSource, ...
    ] = ()
    unconnected_pin_sources: tuple[ComponentPeerUnconnectedPinSource, ...] = ()
    named_power_input_sources: tuple[NamedPowerInputPeerSource, ...] = ()
    generic_peer_pin_open_sources: tuple[ComponentPeerOpenReportSource, ...] = ()

    @classmethod
    def from_candidates(
        cls,
        candidates: Sequence[
            Candidate
            | GenericComponentPeerOpenCandidate
            | GenericPeerPinCandidate
            | PowerInputPeerCandidate
            | UnconnectedPeerPinCandidate
        ],
    ) -> ComponentPeerPinFindingCounts:
        counts: Counter[str] = Counter(item.rule_id for item in candidates)
        generic_candidates: tuple[Candidate | GenericPeerPinCandidate, ...] = tuple(
            item
            for item in candidates
            if item.rule_id == "component.generic_peer_pin_assignment_outlier"
        )
        if any(not isinstance(item, GenericPeerPinCandidate) for item in generic_candidates):
            raise ValueError("Generic peer assignment findings require typed source candidates")
        unconnected_sources: list[ComponentPeerUnconnectedPinSource] = []
        for item in candidates:
            match item:
                case UnconnectedPeerPinCandidate(source_evidence=source_evidence):
                    unconnected_sources.append(
                        source_from_unconnected_peer_evidence(source_evidence)
                    )
                case _:
                    continue
        power_input_sources: list[GenericPowerInputDivergenceSource] = []
        for item in candidates:
            if item.rule_id != "component.peer_power_input_assignment_divergence":
                continue
            match item:
                case PowerInputPeerCandidate(
                    source_evidence=GenericPowerInputDivergenceEvidence() as source_evidence
                ):
                    power_input_sources.append(
                        source_from_generic_power_input_divergence(source_evidence)
                    )
                case _:
                    raise TypeError("Generic power-input findings require typed source candidates")
        named_power_input_sources: list[NamedPowerInputPeerSource] = []
        for item in candidates:
            match item:
                case PowerInputPeerCandidate() as candidate:
                    match candidate.source_evidence:
                        case (
                            NamedPowerInputDivergenceEvidence()
                            | NamedPowerInputOpenEvidence()
                            | NamedPowerInputAllOpenEvidence()
                        ):
                            named_power_input_sources.append(
                                named_power_input_source_from_candidate(candidate)
                            )
                        case _:
                            continue
                case _:
                    continue
        generic_peer_open_sources = tuple(
            generic_component_peer_open_source_from_candidate(item)
            for item in candidates
            if isinstance(item, GenericComponentPeerOpenCandidate)
        )
        return cls(
            power_output_unconnected=counts["component.peer_power_output_unconnected"],
            signal_output_unconnected=counts["component.peer_signal_output_unconnected"],
            signal_input_unconnected=counts["component.peer_signal_input_unconnected"],
            bidirectional_pin_unconnected=counts["component.peer_bidirectional_pin_unconnected"],
            power_input_assignment_divergence=counts[
                "component.peer_power_input_assignment_divergence"
            ],
            power_input_named_assignment_divergence=counts[
                "component.peer_power_input_named_assignment_divergence"
            ],
            power_input_named_all_open=counts["component.peer_power_input_named_all_open"],
            power_input_open_assignment=counts["component.peer_power_input_open_assignment"],
            generic_peer_pin_mixed_open=counts["component.generic_peer_pin_mixed_open"],
            generic_peer_pin_all_open=counts["component.generic_peer_pin_all_open"],
            generic_peer_pin_assignment_outlier=counts[
                "component.generic_peer_pin_assignment_outlier"
            ],
            power_input_assignment_divergence_sources=tuple(power_input_sources),
            generic_peer_pin_assignment_outlier_sources=tuple(
                source_from_generic_peer_outlier(item.source_evidence)
                for item in generic_candidates
                if isinstance(item, GenericPeerPinCandidate)
            ),
            unconnected_pin_sources=tuple(unconnected_sources),
            named_power_input_sources=tuple(named_power_input_sources),
            generic_peer_pin_open_sources=generic_peer_open_sources,
        )

    def for_rule(self, rule_id: ComponentPeerPinRuleId) -> int:
        match rule_id:
            case "component.peer_power_output_unconnected":
                return self.power_output_unconnected
            case "component.peer_signal_output_unconnected":
                return self.signal_output_unconnected
            case "component.peer_signal_input_unconnected":
                return self.signal_input_unconnected
            case "component.peer_bidirectional_pin_unconnected":
                return self.bidirectional_pin_unconnected
            case "component.peer_power_input_assignment_divergence":
                return self.power_input_assignment_divergence
            case "component.peer_power_input_named_assignment_divergence":
                return self.power_input_named_assignment_divergence
            case "component.peer_power_input_named_all_open":
                return self.power_input_named_all_open
            case "component.peer_power_input_open_assignment":
                return self.power_input_open_assignment
            case "component.generic_peer_pin_mixed_open":
                return self.generic_peer_pin_mixed_open
            case "component.generic_peer_pin_all_open":
                return self.generic_peer_pin_all_open
            case "component.generic_peer_pin_assignment_outlier":
                return self.generic_peer_pin_assignment_outlier
            case _ as unreachable:
                assert_never(unreachable)

    def unconnected_sources_for_rule(
        self, rule_id: ComponentPeerPinRuleId
    ) -> tuple[ComponentPeerUnconnectedPinSource, ...]:
        """Select retained open-peer observations for one component rule."""
        return tuple(source for source in self.unconnected_pin_sources if source.rule_id == rule_id)

    def generic_peer_open_sources_for_rule(
        self, rule_id: str
    ) -> tuple[ComponentPeerOpenReportSource, ...]:
        """Select retained open-peer source rows for one rule."""
        return tuple(
            source for source in self.generic_peer_pin_open_sources if source.rule_id == rule_id
        )


@dataclass(frozen=True, slots=True)
class ComponentPeerCandidateResult:
    """Component-peer findings and the counts needed by coverage assembly."""

    candidates: tuple[Candidate, ...]
    finding_counts: ComponentPeerPinFindingCounts

    def __post_init__(self) -> None:
        expected = ComponentPeerPinFindingCounts.from_candidates(self.candidates)
        if self.finding_counts != expected:
            raise ValueError(
                "Component peer finding counts must match theme candidates and their sources"
            )
