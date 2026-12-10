"""Capture and replay source-bound mapped LED current report routes."""

from __future__ import annotations

from collections.abc import Iterable

from .design_lint_led_current_candidate_evidence import LedCurrentRangeCandidate
from .design_lint_led_current_candidates import led_current_range_candidates
from .design_lint_mapped_topology_models import DesignLintMappedCheckRun
from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .led_current_models import LedCurrentMap
from .led_current_range import led_current_map_sha256
from .led_current_range_report_source_models import LedCurrentRangeCandidateReportSourceScan
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract

RULE_ID: DesignLintRuleId = "component.mapped_led_current_range_mismatch"


def capture_led_current_range_report_source_scan(
    candidates: Iterable[Candidate | LedCurrentRangeCandidate],
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...],
    report_netlist_sha256: Digest | None,
    led_map: LedCurrentMap | None,
    observed_netlist: NetlistContract | None,
) -> LedCurrentRangeCandidateReportSourceScan | None:
    """Retain the exact LED map and netlist input behind the mapped rule run."""
    runs = tuple(item for item in mapped_check_runs if item.rule_id == RULE_ID)
    if len(runs) != 1:
        raise ValueError("Mapped LED current reports require exactly one rule execution entry")
    run = runs[0]
    matching = tuple(item for item in candidates if item.rule_id == RULE_ID)

    if run.status == "NOT_CONFIGURED":
        if led_map is not None or matching:
            raise ValueError("Unconfigured LED current rules cannot carry source rows")
        return None
    if led_map is None:
        raise ValueError("Configured LED current runs require their authored map")
    if observed_netlist is None and matching:
        raise ValueError("LED current findings require their observed netlist source")

    map_sha256 = led_current_map_sha256(led_map)
    if run.map_sha256 != map_sha256:
        raise ValueError("LED current source map must match the mapped run digest")
    if run.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Mapped LED current run must match report netlist identity")
    if len(matching) != run.finding_count:
        raise ValueError("LED current source route must match the run finding count")
    for candidate in matching:
        if not isinstance(candidate, LedCurrentRangeCandidate):
            raise TypeError("Mapped LED current findings require typed candidate evidence")
        source = candidate.source_evidence
        if (
            source.led_map != led_map
            or source.observed != observed_netlist
            or source.netlist_sha256 != report_netlist_sha256
        ):
            raise ValueError("LED current candidates must use the selected map and netlist")

    return LedCurrentRangeCandidateReportSourceScan(
        led_map=led_map,
        observed_netlist=observed_netlist,
        map_sha256=map_sha256,
        netlist_sha256=run.netlist_sha256,
        requirement_count=run.requirement_count,
    )


def led_current_range_candidates_from_report_source_scan(
    source_scan: LedCurrentRangeCandidateReportSourceScan,
) -> tuple[Candidate, ...]:
    """Replay the canonical mapped LED evaluator from retained source inputs."""
    if source_scan.observed_netlist is None:
        return ()
    return led_current_range_candidates(
        source_scan.observed_netlist,
        source_scan.led_map,
        source_scan.netlist_sha256,
    )
