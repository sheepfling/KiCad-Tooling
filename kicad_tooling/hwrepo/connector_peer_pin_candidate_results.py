"""Typed connector candidate outputs used by peer-pin coverage."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

from .connector_footprint_all_open_report_candidates import (
    connector_footprint_all_open_report_source,
    connector_footprint_all_open_rule_id,
)
from .connector_footprint_all_open_report_models import (
    ConnectorFootprintAllOpenCandidateSource,
)
from .connector_footprint_named_divergence_report_candidates import (
    connector_footprint_named_divergence_report_source,
)
from .connector_footprint_named_divergence_report_models import (
    ConnectorFootprintNamedDivergenceCandidateSource,
)
from .connector_footprint_named_open_report_candidates import (
    connector_footprint_named_open_report_source,
)
from .connector_footprint_named_open_report_models import (
    ConnectorFootprintNamedOpenCandidateSource,
)
from .connector_footprint_passive_return_divergence import (
    RULE_ID as PASSIVE_RETURN_DIVERGENCE_RULE_ID,
)
from .connector_footprint_peer_coverage_models import (
    ConnectorFootprintPeerPinCandidateSource,
)
from .connector_footprint_peer_pin_report_candidates import (
    connector_footprint_peer_pin_report_source,
)
from .connector_numeric_peer_open_evidence import ConnectorNumericPeerOpenCandidate
from .connector_peer_candidate_evidence import (
    ConnectorPeerPinAssignmentCandidate,
    RepeatedConnectorPinCandidate,
)
from .connector_peer_pin_assignment_outlier_source_models import (
    ConnectorPeerPinAssignmentOutlierCandidateSource,
)
from .connector_peer_pin_divergence_report_candidates import (
    connector_peer_pin_assignment_divergence_report_source,
)
from .connector_peer_pin_divergence_report_models import (
    ConnectorPeerPinAssignmentDivergenceCandidateSource,
)
from .connector_peer_pin_generic_all_open_source_models import (
    ConnectorGenericPeerAllOpenCandidateSource,
)
from .connector_peer_pin_models import ConnectorRepeatedPinCandidateSource
from .connector_peer_pin_numeric_open_source_models import (
    ConnectorNumericPeerOpenCandidateSource,
)
from .connector_peer_pin_passive_return_source_models import (
    ConnectorFootprintPassiveReturnCandidateSource,
)
from .connector_peer_pin_report_candidates import (
    connector_footprint_passive_return_report_source,
    connector_generic_peer_pin_all_open_report_source,
    connector_numeric_peer_open_report_source,
    connector_peer_pin_assignment_outlier_report_source,
    connector_repeated_pin_report_source,
)
from .connector_peer_pin_scan import (
    ConnectorPeerPinAssignmentDivergence,
    ConnectorPeerPinAssignmentOutlier,
)
from .design_lint_connector_all_open_candidate_evidence import (
    ALL_OPEN_GENERIC_CONNECTOR_RULE_ID,
    ConnectorAllOpenPeerPinCandidate,
)
from .design_lint_connector_footprint_all_open_candidate_evidence import (
    ConnectorFootprintAllOpenCandidate,
)
from .design_lint_connector_footprint_candidate_evidence import (
    ConnectorFootprintPeerPinCandidate,
)
from .design_lint_connector_footprint_named_divergence_evidence import (
    ConnectorFootprintNamedDivergenceCandidate,
)
from .design_lint_connector_footprint_named_open_evidence import (
    ConnectorNamedOpenCandidate,
)
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate

_FOOTPRINT_OPEN_OUTLIER_RULE_IDS: frozenset[DesignLintRuleId] = frozenset(
    {
        "connector.footprint_peer_pin_open_outlier",
        "connector.footprint_named_power_input_open_outlier",
        "connector.footprint_named_signal_input_open_outlier",
        "connector.footprint_named_power_output_open_outlier",
        "connector.footprint_named_signal_output_open_outlier",
        "connector.footprint_named_signal_mode_dependent_open_outlier",
        "connector.footprint_named_passive_open_outlier",
        "connector.footprint_passive_supply_open_outlier",
    }
)
_NAMED_FOOTPRINT_DIVERGENCE_RULE_IDS: frozenset[DesignLintRuleId] = frozenset(
    {
        "connector.footprint_named_signal_assignment_divergence",
        "connector.footprint_named_power_input_assignment_divergence",
        "connector.footprint_named_power_output_assignment_divergence",
        "connector.footprint_named_passive_assignment_divergence",
        "connector.footprint_passive_supply_assignment_divergence",
    }
)
_NAMED_FOOTPRINT_ALL_OPEN_RULE_IDS: frozenset[DesignLintRuleId] = frozenset(
    {
        "connector.footprint_named_power_input_all_open",
        "connector.footprint_named_power_output_all_open",
        "connector.footprint_named_signal_all_open",
        "connector.footprint_passive_supply_all_open",
    }
)
_FOOTPRINT_PEER_PIN_REPORT_RULE_IDS: frozenset[DesignLintRuleId] = frozenset(
    {
        "connector.footprint_peer_pin_assignment_divergence",
        "connector.footprint_peer_pin_open_outlier",
        "connector.footprint_peer_pin_all_open",
    }
)
_NAMED_FOOTPRINT_OPEN_OUTLIER_RULE_IDS: frozenset[DesignLintRuleId] = frozenset(
    _FOOTPRINT_OPEN_OUTLIER_RULE_IDS - {"connector.footprint_peer_pin_open_outlier"}
)


@dataclass(frozen=True, slots=True)
class ConnectorPeerPinFindingCounts:
    """Connector findings that reconcile candidate output with peer coverage."""

    repeated_function_finding_count: int = 0
    peer_pin_outlier_finding_count: int = 0
    peer_pin_divergence_finding_count: int = 0
    generic_peer_pin_all_open_finding_count: int = 0
    generic_peer_pin_open_outlier_finding_count: int = 0
    repeated_function_candidate_sources: tuple[ConnectorRepeatedPinCandidateSource, ...] = ()
    peer_pin_divergence_candidate_sources: tuple[
        ConnectorPeerPinAssignmentDivergenceCandidateSource, ...
    ] = ()
    part_id_peer_pin_outlier_finding_count: int = 0
    part_id_peer_pin_divergence_finding_count: int = 0
    footprint_peer_pin_divergence_finding_count: int = 0
    footprint_peer_pin_unanchored_divergence_finding_count: int = 0
    footprint_peer_unreviewed_scope_finding_count: int = 0
    footprint_peer_uncovered_scope_finding_count: int = 0
    footprint_named_signal_divergence_finding_count: int = 0
    footprint_named_power_input_divergence_finding_count: int = 0
    footprint_named_power_input_all_open_finding_count: int = 0
    footprint_passive_supply_all_open_finding_count: int = 0
    footprint_named_power_output_all_open_finding_count: int = 0
    footprint_named_signal_all_open_finding_count: int = 0
    footprint_named_power_output_divergence_finding_count: int = 0
    footprint_named_passive_divergence_finding_count: int = 0
    footprint_passive_supply_divergence_finding_count: int = 0
    footprint_passive_return_divergence_finding_count: int = 0
    footprint_peer_pin_open_outlier_finding_count: int = 0
    generic_footprint_peer_pin_open_outlier_finding_count: int = 0
    footprint_peer_pin_all_open_finding_count: int = 0
    generic_peer_pin_all_open_candidate_sources: tuple[
        ConnectorGenericPeerAllOpenCandidateSource, ...
    ] = ()
    generic_peer_pin_open_outlier_candidate_sources: tuple[
        ConnectorNumericPeerOpenCandidateSource, ...
    ] = ()
    peer_pin_assignment_outlier_candidate_sources: tuple[
        ConnectorPeerPinAssignmentOutlierCandidateSource, ...
    ] = ()
    footprint_passive_return_candidate_sources: tuple[
        ConnectorFootprintPassiveReturnCandidateSource, ...
    ] = ()
    footprint_named_divergence_candidate_sources: tuple[
        ConnectorFootprintNamedDivergenceCandidateSource, ...
    ] = ()
    footprint_named_all_open_candidate_sources: tuple[
        ConnectorFootprintAllOpenCandidateSource, ...
    ] = ()
    footprint_named_open_outlier_candidate_sources: tuple[
        ConnectorFootprintNamedOpenCandidateSource, ...
    ] = ()
    footprint_peer_pin_candidate_sources: tuple[ConnectorFootprintPeerPinCandidateSource, ...] = ()

    @classmethod
    def from_candidates(
        cls, candidates: Sequence[Candidate | ConnectorAllOpenPeerPinCandidate]
    ) -> ConnectorPeerPinFindingCounts:
        """Summarize connector-owned candidate findings for coverage assembly."""
        items = tuple(candidates)
        counts: Counter[DesignLintRuleId] = Counter(item.rule_id for item in items)
        repeated_candidates: tuple[Candidate | RepeatedConnectorPinCandidate, ...] = tuple(
            item for item in items if item.rule_id == "connector.repeated_pin_function"
        )
        for item in repeated_candidates:
            match item:
                case RepeatedConnectorPinCandidate():
                    continue
                case _:
                    raise ValueError(
                        "Repeated connector-pin findings must retain typed source evidence"
                    )
        typed_repeated_candidates = cast(
            tuple[RepeatedConnectorPinCandidate, ...], repeated_candidates
        )
        generic_peer_candidates: tuple[Candidate | ConnectorAllOpenPeerPinCandidate, ...] = tuple(
            item for item in items if item.rule_id == ALL_OPEN_GENERIC_CONNECTOR_RULE_ID
        )
        if any(
            not isinstance(item, ConnectorAllOpenPeerPinCandidate)
            for item in generic_peer_candidates
        ):
            raise ValueError(
                "Generic connector all-open candidates must retain typed source evidence"
            )
        outlier_candidates = tuple(
            item for item in items if item.rule_id == "connector.peer_pin_assignment_outlier"
        )
        if any(
            not isinstance(item, ConnectorPeerPinAssignmentCandidate) for item in outlier_candidates
        ):
            raise ValueError("Connector peer-pin outliers must retain typed source evidence")
        typed_outlier_candidates = tuple(
            item
            for item in outlier_candidates
            if isinstance(item, ConnectorPeerPinAssignmentCandidate)
            and isinstance(item.source_evidence, ConnectorPeerPinAssignmentOutlier)
        )
        if len(typed_outlier_candidates) != len(outlier_candidates):
            raise ValueError("Connector peer-pin outlier candidates need outlier source rows")
        divergence_candidates = tuple(
            item for item in items if item.rule_id == "connector.peer_pin_assignment_divergence"
        )
        for item in divergence_candidates:
            match item:
                case ConnectorPeerPinAssignmentCandidate(
                    source_evidence=ConnectorPeerPinAssignmentDivergence()
                ):
                    continue
                case _:
                    raise ValueError(
                        "Connector peer-pin divergences must retain typed source evidence"
                    )
        typed_divergence_candidates = cast(
            tuple[ConnectorPeerPinAssignmentCandidate, ...], divergence_candidates
        )
        numeric_open_candidates = tuple(
            item for item in items if item.rule_id == "connector.generic_peer_pin_open_outlier"
        )
        if any(
            not isinstance(item, ConnectorNumericPeerOpenCandidate)
            for item in numeric_open_candidates
        ):
            raise ValueError(
                "Numeric connector peer-open findings must retain typed source evidence"
            )
        typed_numeric_open_candidates = cast(
            tuple[ConnectorNumericPeerOpenCandidate, ...],
            numeric_open_candidates,
        )
        passive_return_candidates = tuple(
            item for item in items if item.rule_id == PASSIVE_RETURN_DIVERGENCE_RULE_ID
        )
        for item in passive_return_candidates:
            match item:
                case ConnectorFootprintNamedDivergenceCandidate():
                    continue
                case _:
                    raise ValueError("Passive-return findings must retain typed source evidence")
        typed_passive_return_candidates = cast(
            tuple[ConnectorFootprintNamedDivergenceCandidate, ...], passive_return_candidates
        )
        named_divergence_candidates = tuple(
            item for item in items if item.rule_id in _NAMED_FOOTPRINT_DIVERGENCE_RULE_IDS
        )
        for item in named_divergence_candidates:
            match item:
                case ConnectorFootprintNamedDivergenceCandidate():
                    if item.source_evidence.rule_id not in _NAMED_FOOTPRINT_DIVERGENCE_RULE_IDS:
                        raise ValueError(
                            "Named divergence candidates need matching source evidence"
                        )
                case _:
                    raise ValueError("Named-divergence findings must retain typed source evidence")
        typed_named_divergence_candidates = cast(
            tuple[ConnectorFootprintNamedDivergenceCandidate, ...],
            named_divergence_candidates,
        )
        named_all_open_candidates = tuple(
            item for item in items if item.rule_id in _NAMED_FOOTPRINT_ALL_OPEN_RULE_IDS
        )
        for item in named_all_open_candidates:
            match item:
                case ConnectorFootprintAllOpenCandidate():
                    if (
                        connector_footprint_all_open_rule_id(item.source_evidence.kind)
                        != item.rule_id
                    ):
                        raise ValueError("Named all-open candidates need matching source evidence")
                case _:
                    raise ValueError("Named all-open findings must retain typed source evidence")
        typed_named_all_open_candidates = cast(
            tuple[ConnectorFootprintAllOpenCandidate, ...], named_all_open_candidates
        )
        footprint_peer_pin_candidates = tuple(
            item for item in items if item.rule_id in _FOOTPRINT_PEER_PIN_REPORT_RULE_IDS
        )
        for item in footprint_peer_pin_candidates:
            match item:
                case ConnectorFootprintPeerPinCandidate():
                    continue
                case _:
                    raise ValueError("Footprint peer findings must retain typed source evidence")
        typed_footprint_peer_pin_candidates = cast(
            tuple[ConnectorFootprintPeerPinCandidate, ...], footprint_peer_pin_candidates
        )
        named_open_outlier_candidates: tuple[Candidate | ConnectorNamedOpenCandidate, ...] = tuple(
            item for item in items if item.rule_id in _NAMED_FOOTPRINT_OPEN_OUTLIER_RULE_IDS
        )
        for item in named_open_outlier_candidates:
            match item:
                case ConnectorNamedOpenCandidate():
                    continue
                case _:
                    raise ValueError(
                        "Named footprint open-outliers must retain typed source evidence"
                    )
        typed_named_open_outlier_candidates = cast(
            tuple[ConnectorNamedOpenCandidate, ...], named_open_outlier_candidates
        )
        return cls(
            repeated_function_finding_count=counts["connector.repeated_pin_function"],
            repeated_function_candidate_sources=tuple(
                connector_repeated_pin_report_source(item) for item in typed_repeated_candidates
            ),
            peer_pin_outlier_finding_count=counts["connector.peer_pin_assignment_outlier"],
            peer_pin_divergence_finding_count=counts["connector.peer_pin_assignment_divergence"],
            peer_pin_divergence_candidate_sources=tuple(
                connector_peer_pin_assignment_divergence_report_source(item)
                for item in typed_divergence_candidates
            ),
            generic_peer_pin_all_open_finding_count=counts["connector.generic_peer_pin_all_open"],
            generic_peer_pin_open_outlier_finding_count=counts[
                "connector.generic_peer_pin_open_outlier"
            ],
            generic_peer_pin_open_outlier_candidate_sources=tuple(
                connector_numeric_peer_open_report_source(item)
                for item in typed_numeric_open_candidates
            ),
            part_id_peer_pin_outlier_finding_count=sum(
                item.rule_id == "connector.peer_pin_assignment_outlier"
                and item.evidence.get("peer_identity_basis") == ("part_id",)
                for item in items
            ),
            part_id_peer_pin_divergence_finding_count=sum(
                item.rule_id == "connector.peer_pin_assignment_divergence"
                and item.evidence.get("peer_identity_basis") == ("part_id",)
                for item in items
            ),
            footprint_peer_pin_divergence_finding_count=counts[
                "connector.footprint_peer_pin_assignment_divergence"
            ],
            footprint_peer_pin_unanchored_divergence_finding_count=counts[
                "connector.footprint_peer_pin_unanchored_assignment_divergence"
            ],
            footprint_peer_unreviewed_scope_finding_count=counts[
                "connector.footprint_peer_unanchored_scope_unreviewed"
            ],
            footprint_peer_uncovered_scope_finding_count=counts[
                "connector.footprint_peer_unanchored_scope_coverage_missing"
            ],
            footprint_named_signal_divergence_finding_count=counts[
                "connector.footprint_named_signal_assignment_divergence"
            ],
            footprint_named_power_input_divergence_finding_count=counts[
                "connector.footprint_named_power_input_assignment_divergence"
            ],
            footprint_named_power_input_all_open_finding_count=counts[
                "connector.footprint_named_power_input_all_open"
            ],
            footprint_passive_supply_all_open_finding_count=counts[
                "connector.footprint_passive_supply_all_open"
            ],
            footprint_named_power_output_all_open_finding_count=counts[
                "connector.footprint_named_power_output_all_open"
            ],
            footprint_named_signal_all_open_finding_count=counts[
                "connector.footprint_named_signal_all_open"
            ],
            footprint_named_power_output_divergence_finding_count=counts[
                "connector.footprint_named_power_output_assignment_divergence"
            ],
            footprint_named_passive_divergence_finding_count=counts[
                "connector.footprint_named_passive_assignment_divergence"
            ],
            footprint_passive_supply_divergence_finding_count=counts[
                "connector.footprint_passive_supply_assignment_divergence"
            ],
            footprint_passive_return_divergence_finding_count=counts[
                "connector.footprint_passive_return_assignment_divergence"
            ],
            footprint_peer_pin_open_outlier_finding_count=sum(
                item.rule_id in _FOOTPRINT_OPEN_OUTLIER_RULE_IDS for item in items
            ),
            generic_footprint_peer_pin_open_outlier_finding_count=counts[
                "connector.footprint_peer_pin_open_outlier"
            ],
            footprint_peer_pin_all_open_finding_count=counts[
                "connector.footprint_peer_pin_all_open"
            ],
            generic_peer_pin_all_open_candidate_sources=tuple(
                connector_generic_peer_pin_all_open_report_source(item)
                for item in generic_peer_candidates
                if isinstance(item, ConnectorAllOpenPeerPinCandidate)
            ),
            peer_pin_assignment_outlier_candidate_sources=tuple(
                connector_peer_pin_assignment_outlier_report_source(item)
                for item in typed_outlier_candidates
            ),
            footprint_passive_return_candidate_sources=tuple(
                connector_footprint_passive_return_report_source(item)
                for item in typed_passive_return_candidates
            ),
            footprint_named_divergence_candidate_sources=tuple(
                connector_footprint_named_divergence_report_source(item)
                for item in typed_named_divergence_candidates
            ),
            footprint_named_all_open_candidate_sources=tuple(
                connector_footprint_all_open_report_source(
                    item.source_evidence.scan,
                    item.source_evidence.item,
                    item.source_evidence.kind,
                )
                for item in typed_named_all_open_candidates
            ),
            footprint_named_open_outlier_candidate_sources=tuple(
                connector_footprint_named_open_report_source(item)
                for item in typed_named_open_outlier_candidates
            ),
            footprint_peer_pin_candidate_sources=tuple(
                connector_footprint_peer_pin_report_source(item)
                for item in typed_footprint_peer_pin_candidates
            ),
        )


@dataclass(frozen=True, slots=True)
class ConnectorCandidateResult:
    """Connector findings and their coverage-reconciliation data."""

    candidates: tuple[Candidate, ...]
    peer_pin_finding_counts: ConnectorPeerPinFindingCounts

    def __post_init__(self) -> None:
        expected = ConnectorPeerPinFindingCounts.from_candidates(self.candidates)
        if self.peer_pin_finding_counts != expected:
            raise ValueError("Connector finding counts must match connector candidates")
