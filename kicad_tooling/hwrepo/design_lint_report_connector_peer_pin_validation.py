"""Reconcile connector all-open peer findings with retained candidate sources."""

from __future__ import annotations

from .connector_footprint_all_open_report_candidates import (
    connector_footprint_all_open_report_candidate,
)
from .connector_footprint_named_divergence_report_candidates import (
    connector_footprint_named_divergence_report_candidate,
)
from .connector_footprint_named_open_report_candidates import (
    connector_footprint_named_open_report_candidate,
)
from .connector_footprint_peer_coverage_models import ConnectorFootprintPeerPinCoverage
from .connector_footprint_peer_pin_report_candidates import (
    connector_footprint_peer_pin_report_candidate,
)
from .connector_peer_pin_divergence_report_candidates import (
    connector_peer_pin_assignment_divergence_report_candidate,
)
from .connector_peer_pin_divergence_report_models import (
    ConnectorPeerPinAssignmentDivergenceCandidateSource,
)
from .connector_peer_pin_models import ConnectorPeerPinHeuristicCoverage
from .connector_peer_pin_report_candidates import (
    connector_footprint_passive_return_report_candidate,
    connector_generic_peer_pin_all_open_report_candidate,
    connector_numeric_peer_open_report_candidate,
    connector_peer_pin_assignment_outlier_report_candidate,
    connector_repeated_pin_report_candidate,
)
from .design_lint_finding_models import DesignLintFinding
from .design_lint_report_candidate_validation import validate_report_candidate_projection
from .model_primitives import Digest

_RULE_ID = "connector.generic_peer_pin_all_open"
_RULE_IDS = frozenset({_RULE_ID})
_SOURCE_REQUIRED = "Design-lint schema v23 requires connector all-open candidate sources"
_FINDING_MISMATCH = "Generic connector all-open findings must match retained candidate source rows"
_OUTLIER_RULE_ID = "connector.peer_pin_assignment_outlier"
_OUTLIER_SOURCE_REQUIRED = "Design-lint schema v24 requires connector peer-pin outlier source rows"
_OUTLIER_FINDING_MISMATCH = (
    "Connector peer-pin outlier findings must match retained candidate source rows"
)
_NUMERIC_OPEN_RULE_ID = "connector.generic_peer_pin_open_outlier"
_NUMERIC_OPEN_SOURCE_REQUIRED = (
    "Design-lint schema v25 requires numeric connector peer-open source rows"
)
_NUMERIC_OPEN_FINDING_MISMATCH = (
    "Numeric connector peer-open findings must match retained candidate source rows"
)
_REPEATED_RULE_ID = "connector.repeated_pin_function"
_REPEATED_SOURCE_REQUIRED = "Design-lint schema v27 requires repeated connector-pin source rows"
_REPEATED_FINDING_MISMATCH = (
    "Repeated connector-pin findings must match retained candidate source rows"
)
_PASSIVE_RETURN_RULE_ID = "connector.footprint_passive_return_assignment_divergence"
_PASSIVE_RETURN_SOURCE_REQUIRED = (
    "Design-lint schema v28 requires passive-return connector source rows"
)
_PASSIVE_RETURN_FINDING_MISMATCH = (
    "Passive-return connector findings must match retained candidate source rows"
)
_NAMED_DIVERGENCE_RULE_IDS = frozenset(
    {
        "connector.footprint_named_signal_assignment_divergence",
        "connector.footprint_named_power_input_assignment_divergence",
        "connector.footprint_named_power_output_assignment_divergence",
        "connector.footprint_named_passive_assignment_divergence",
        "connector.footprint_passive_supply_assignment_divergence",
    }
)
_NAMED_DIVERGENCE_SOURCE_REQUIRED = (
    "Design-lint schema v29 requires named connector-divergence source rows"
)
_NAMED_DIVERGENCE_FINDING_MISMATCH = (
    "Named connector-divergence findings must match retained candidate source rows"
)
_NAMED_ALL_OPEN_RULE_IDS = frozenset(
    {
        "connector.footprint_named_power_input_all_open",
        "connector.footprint_named_power_output_all_open",
        "connector.footprint_named_signal_all_open",
        "connector.footprint_passive_supply_all_open",
    }
)
_NAMED_ALL_OPEN_SOURCE_REQUIRED = (
    "Design-lint schema v30 requires named connector all-open source rows"
)
_NAMED_ALL_OPEN_FINDING_MISMATCH = (
    "Named connector all-open findings must match retained candidate source rows"
)
_PEER_DIVERGENCE_RULE_IDS = frozenset({"connector.peer_pin_assignment_divergence"})
_PEER_DIVERGENCE_SOURCE_REQUIRED = (
    "Design-lint schema v31 requires generic connector divergence source rows"
)
_PEER_DIVERGENCE_FINDING_MISMATCH = (
    "Generic connector divergence findings must match retained candidate source rows"
)
_FOOTPRINT_PEER_PIN_SCHEMA46_RULE_IDS = frozenset(
    {
        "connector.footprint_peer_pin_assignment_divergence",
        "connector.footprint_peer_pin_all_open",
    }
)
_FOOTPRINT_PEER_PIN_OPEN_OUTLIER_RULE_ID = "connector.footprint_peer_pin_open_outlier"
_FOOTPRINT_PEER_PIN_SOURCE_REQUIRED = (
    "Design-lint schema v46 requires generic footprint-peer candidate source rows"
)
_FOOTPRINT_PEER_PIN_FINDING_MISMATCH = (
    "Generic footprint-peer findings must match retained candidate source rows"
)
_NAMED_FOOTPRINT_OPEN_RULE_IDS = frozenset(
    {
        "connector.footprint_named_power_input_open_outlier",
        "connector.footprint_named_power_output_open_outlier",
        "connector.footprint_named_signal_input_open_outlier",
        "connector.footprint_named_signal_output_open_outlier",
        "connector.footprint_named_passive_open_outlier",
        "connector.footprint_named_signal_mode_dependent_open_outlier",
        "connector.footprint_passive_supply_open_outlier",
    }
)
_NAMED_FOOTPRINT_OPEN_SOURCE_REQUIRED = (
    "Design-lint schema v48 requires named footprint open-outlier source rows"
)
_NAMED_FOOTPRINT_OPEN_FINDING_MISMATCH = (
    "Named footprint open-outlier findings must match retained candidate source rows"
)


def validate_connector_footprint_peer_pin_findings(
    *,
    coverage: ConnectorFootprintPeerPinCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    require_source_rows: bool,
    require_open_outlier_source_rows: bool = False,
) -> None:
    """Replay generic footprint candidates required by the report schema."""
    replay_rule_ids = (
        _FOOTPRINT_PEER_PIN_SCHEMA46_RULE_IDS | {_FOOTPRINT_PEER_PIN_OPEN_OUTLIER_RULE_ID}
        if require_open_outlier_source_rows
        else _FOOTPRINT_PEER_PIN_SCHEMA46_RULE_IDS
    )
    relevant_findings = tuple(finding for finding in findings if finding.rule_id in replay_rule_ids)
    if coverage is None:
        if require_source_rows and relevant_findings:
            raise ValueError("Footprint-peer findings require retained footprint coverage")
        return
    sources = coverage.footprint_peer_pin_candidate_sources
    if require_source_rows and sources is None:
        raise ValueError(_FOOTPRINT_PEER_PIN_SOURCE_REQUIRED)
    if not complete or sources is None:
        return
    validate_report_candidate_projection(
        findings,
        (connector_footprint_peer_pin_report_candidate(source) for source in sources),
        replay_rule_ids,
        _FOOTPRINT_PEER_PIN_FINDING_MISMATCH,
    )


def validate_connector_footprint_named_open_outlier_findings(
    *,
    coverage: ConnectorFootprintPeerPinCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Replay each rule-specific named footprint open-outlier from native source rows."""
    relevant_findings = tuple(
        finding for finding in findings if finding.rule_id in _NAMED_FOOTPRINT_OPEN_RULE_IDS
    )
    if coverage is None:
        if require_source_rows and relevant_findings:
            raise ValueError("Named footprint open-outlier findings require footprint coverage")
        return
    sources = coverage.footprint_named_open_outlier_candidate_sources
    if require_source_rows and sources is None:
        raise ValueError(_NAMED_FOOTPRINT_OPEN_SOURCE_REQUIRED)
    if sources is not None and len(sources) != len(relevant_findings):
        raise ValueError("Named footprint open-outlier source rows must match their finding count")
    if not complete or sources is None:
        return
    validate_report_candidate_projection(
        findings,
        (connector_footprint_named_open_report_candidate(source) for source in sources),
        _NAMED_FOOTPRINT_OPEN_RULE_IDS,
        _NAMED_FOOTPRINT_OPEN_FINDING_MISMATCH,
    )


def validate_connector_peer_pin_divergence_findings(
    *,
    coverage: ConnectorPeerPinHeuristicCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Rebuild generic connector assignment divergences from typed report rows."""
    divergence_findings = tuple(
        finding for finding in findings if finding.rule_id in _PEER_DIVERGENCE_RULE_IDS
    )
    if coverage is None:
        if require_source_rows and divergence_findings:
            raise ValueError("Connector divergence findings require peer-pin coverage")
        return
    sources: tuple[ConnectorPeerPinAssignmentDivergenceCandidateSource, ...] | None = (
        coverage.peer_pin_divergence_candidate_sources
    )
    expected_count = coverage.peer_pin_divergence_finding_count
    if require_source_rows and sources is None:
        raise ValueError(_PEER_DIVERGENCE_SOURCE_REQUIRED)
    if sources is None:
        if complete and len(divergence_findings) != expected_count:
            raise ValueError("Connector divergence counts must match report findings")
        return
    if len(sources) != expected_count:
        raise ValueError("Connector divergence source rows must match their finding count")
    part_id_source_count = sum(source.peer_identity_basis == "part_id" for source in sources)
    if part_id_source_count != coverage.part_id_alias_coverage.divergence_finding_count:
        raise ValueError("PART_ID divergence source rows must match their finding count")
    if not complete:
        return
    validate_report_candidate_projection(
        findings,
        (connector_peer_pin_assignment_divergence_report_candidate(source) for source in sources),
        _PEER_DIVERGENCE_RULE_IDS,
        _PEER_DIVERGENCE_FINDING_MISMATCH,
    )


def validate_connector_footprint_named_divergence_findings(
    *,
    coverage: ConnectorPeerPinHeuristicCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Rebuild five named footprint-divergence rules from typed report rows."""
    named_findings = tuple(
        finding for finding in findings if finding.rule_id in _NAMED_DIVERGENCE_RULE_IDS
    )
    if coverage is None:
        if require_source_rows and named_findings:
            raise ValueError("Named-divergence findings require retained connector peer coverage")
        return
    sources = coverage.footprint_named_divergence_candidate_sources
    expected_count = sum(
        (
            coverage.footprint_alias_coverage.named_signal_divergence_finding_count,
            coverage.footprint_alias_coverage.named_power_input_divergence_finding_count,
            coverage.footprint_alias_coverage.named_power_output_divergence_finding_count,
            coverage.footprint_alias_coverage.named_passive_divergence_finding_count,
        )
    )
    if require_source_rows and sources is None:
        raise ValueError(_NAMED_DIVERGENCE_SOURCE_REQUIRED)
    if sources is None:
        if complete and len(named_findings) != expected_count:
            raise ValueError("Named-divergence counts must match report findings")
        return
    if len(sources) != expected_count:
        raise ValueError("Named-divergence source rows must match their finding counts")
    if not complete:
        return
    validate_report_candidate_projection(
        findings,
        (connector_footprint_named_divergence_report_candidate(source) for source in sources),
        _NAMED_DIVERGENCE_RULE_IDS,
        _NAMED_DIVERGENCE_FINDING_MISMATCH,
    )


def validate_connector_footprint_named_all_open_findings(
    *,
    coverage: ConnectorPeerPinHeuristicCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Rebuild four named footprint all-open rules from typed native report rows."""
    named_findings = tuple(
        finding for finding in findings if finding.rule_id in _NAMED_ALL_OPEN_RULE_IDS
    )
    if coverage is None:
        if require_source_rows and named_findings:
            raise ValueError("Named all-open findings require retained connector peer coverage")
        return
    sources = coverage.footprint_named_all_open_candidate_sources
    expected_count = sum(
        (
            coverage.footprint_alias_coverage.named_power_input_all_open_finding_count,
            coverage.footprint_alias_coverage.named_power_output_all_open_finding_count,
            coverage.footprint_alias_coverage.named_signal_all_open_finding_count,
            coverage.footprint_alias_coverage.passive_supply_all_open_finding_count,
        )
    )
    if require_source_rows and sources is None:
        raise ValueError(_NAMED_ALL_OPEN_SOURCE_REQUIRED)
    if sources is None:
        if complete and len(named_findings) != expected_count:
            raise ValueError("Named all-open counts must match report findings")
        return
    if len(sources) != expected_count:
        raise ValueError("Named all-open source rows must match their finding counts")
    if not complete:
        return
    validate_report_candidate_projection(
        findings,
        (connector_footprint_all_open_report_candidate(source) for source in sources),
        _NAMED_ALL_OPEN_RULE_IDS,
        _NAMED_ALL_OPEN_FINDING_MISMATCH,
    )


def validate_connector_footprint_passive_return_findings(
    *,
    coverage: ConnectorPeerPinHeuristicCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Rebuild passive-return peer findings from typed report source rows."""
    return_findings = tuple(
        finding for finding in findings if finding.rule_id == _PASSIVE_RETURN_RULE_ID
    )
    if coverage is None:
        if require_source_rows and return_findings:
            raise ValueError("Passive-return findings require retained connector peer coverage")
        return
    sources = coverage.footprint_passive_return_candidate_sources
    expected_count = coverage.footprint_alias_coverage.passive_return_divergence_finding_count
    if require_source_rows and sources is None:
        raise ValueError(_PASSIVE_RETURN_SOURCE_REQUIRED)
    if sources is None:
        if complete and len(return_findings) != expected_count:
            raise ValueError("Passive-return connector counts must match report findings")
        return
    if len(sources) != expected_count:
        raise ValueError("Passive-return source rows must match their finding count")
    if not complete:
        return
    validate_report_candidate_projection(
        findings,
        (connector_footprint_passive_return_report_candidate(source) for source in sources),
        frozenset({_PASSIVE_RETURN_RULE_ID}),
        _PASSIVE_RETURN_FINDING_MISMATCH,
    )


def validate_connector_repeated_pin_findings(
    *,
    coverage: ConnectorPeerPinHeuristicCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Rebuild repeated-function findings from their typed source rows."""
    repeated_findings = tuple(
        finding for finding in findings if finding.rule_id == _REPEATED_RULE_ID
    )
    if coverage is None:
        if require_source_rows and repeated_findings:
            raise ValueError("Repeated connector-pin findings require retained peer coverage")
        return
    sources = coverage.repeated_function_candidate_sources
    if require_source_rows and sources is None:
        raise ValueError(_REPEATED_SOURCE_REQUIRED)
    if sources is not None and len(sources) != coverage.repeated_function_finding_count:
        raise ValueError("Repeated connector-pin source rows must match their finding count")
    if not complete:
        return
    if sources is None:
        if len(repeated_findings) != coverage.repeated_function_finding_count:
            raise ValueError("Repeated connector-pin candidate counts must match report findings")
        return
    validate_report_candidate_projection(
        findings,
        (connector_repeated_pin_report_candidate(source) for source in sources),
        frozenset({_REPEATED_RULE_ID}),
        _REPEATED_FINDING_MISMATCH,
    )


def validate_connector_generic_all_open_findings(
    *,
    coverage: ConnectorPeerPinHeuristicCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    netlist_sha256: Digest | None,
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Use legacy counts or exact generic all-open projections by report schema."""
    all_open_findings = tuple(finding for finding in findings if finding.rule_id == _RULE_ID)
    if coverage is None:
        if require_source_rows and all_open_findings:
            raise ValueError("Generic connector all-open findings require retained peer coverage")
        return
    if coverage.netlist_sha256 != netlist_sha256:
        raise ValueError("Generic connector all-open source rows must match the report netlist")
    sources = coverage.generic_peer_pin_all_open_candidate_sources
    if require_source_rows and sources is None:
        raise ValueError(_SOURCE_REQUIRED)
    if sources is not None and len(sources) != coverage.generic_peer_pin_all_open_finding_count:
        raise ValueError("Generic all-open source rows must match their finding count")
    if not complete or sources is None:
        return
    validate_report_candidate_projection(
        findings,
        (connector_generic_peer_pin_all_open_report_candidate(source) for source in sources),
        _RULE_IDS,
        _FINDING_MISMATCH,
    )


def validate_connector_peer_pin_assignment_outlier_findings(
    *,
    coverage: ConnectorPeerPinHeuristicCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    netlist_sha256: Digest | None,
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Rebuild outlier projections from typed source rows for current reports."""
    outlier_findings = tuple(finding for finding in findings if finding.rule_id == _OUTLIER_RULE_ID)
    if coverage is None:
        if require_source_rows and outlier_findings:
            raise ValueError("Connector peer-pin outlier findings require retained peer coverage")
        return
    if coverage.netlist_sha256 != netlist_sha256:
        raise ValueError("Connector peer-pin outlier rows must match the report netlist")
    sources = coverage.peer_pin_assignment_outlier_candidate_sources
    if require_source_rows and sources is None:
        raise ValueError(_OUTLIER_SOURCE_REQUIRED)
    if sources is not None and len(sources) != coverage.peer_pin_outlier_finding_count:
        raise ValueError("Connector outlier source rows must match their finding count")
    if not complete or sources is None:
        return
    validate_report_candidate_projection(
        findings,
        (connector_peer_pin_assignment_outlier_report_candidate(source) for source in sources),
        frozenset({_OUTLIER_RULE_ID}),
        _OUTLIER_FINDING_MISMATCH,
    )


def validate_connector_numeric_peer_open_findings(
    *,
    coverage: ConnectorPeerPinHeuristicCoverage | None,
    findings: tuple[DesignLintFinding, ...],
    netlist_sha256: Digest | None,
    complete: bool,
    require_source_rows: bool,
) -> None:
    """Rebuild numeric-only peer-open projections from typed source rows."""
    numeric_open_findings = tuple(
        finding for finding in findings if finding.rule_id == _NUMERIC_OPEN_RULE_ID
    )
    if coverage is None:
        if require_source_rows and numeric_open_findings:
            raise ValueError("Numeric connector peer-open findings require retained peer coverage")
        return
    if coverage.netlist_sha256 != netlist_sha256:
        raise ValueError("Numeric connector peer-open rows must match the report netlist")
    sources = coverage.generic_peer_pin_open_outlier_candidate_sources
    if require_source_rows and sources is None:
        raise ValueError(_NUMERIC_OPEN_SOURCE_REQUIRED)
    if sources is not None and len(sources) != coverage.generic_peer_pin_open_outlier_finding_count:
        raise ValueError("Numeric peer-open source rows must match their finding count")
    if not complete or sources is None:
        return
    validate_report_candidate_projection(
        findings,
        (connector_numeric_peer_open_report_candidate(source) for source in sources),
        frozenset({_NUMERIC_OPEN_RULE_ID}),
        _NUMERIC_OPEN_FINDING_MISMATCH,
    )
