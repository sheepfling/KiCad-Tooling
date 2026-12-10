"""Capture and replay source-bound mapped USB data-path reports."""

from __future__ import annotations

from collections.abc import Iterable

from .design_lint_mapped_topology_models import (
    DesignLintMappedCheckRun,
    MappedTopologyRuleId,
)
from .design_lint_types import Candidate
from .design_lint_usb_data_path_candidate_evidence import UsbDataPathCandidate
from .design_lint_usb_data_path_candidates import usb_data_path_candidates
from .design_lint_usb_data_path_inputs import UsbDataPathCandidateInputs
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .usb_data_path_report_source_models import UsbDataPathCandidateReportSourceScan

RULE_ID: MappedTopologyRuleId = "bus.usb_data_path_mismatch"


def capture_usb_data_path_report_source_scan(
    candidates: Iterable[Candidate | UsbDataPathCandidate],
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...],
    report_netlist_sha256: Digest | None,
    usb_data_path: UsbDataPathCandidateInputs,
    observed_netlist: NetlistContract | None,
) -> UsbDataPathCandidateReportSourceScan | None:
    """Retain the selected map and exact observation behind the mapped USB run."""
    runs = tuple(item for item in mapped_check_runs if item.rule_id == RULE_ID)
    if len(runs) != 1:
        raise ValueError("Mapped USB data-path reports require one rule execution entry")
    run = runs[0]
    matching: tuple[Candidate | UsbDataPathCandidate, ...] = tuple(
        item for item in candidates if item.rule_id == RULE_ID
    )

    if run.status == "NOT_CONFIGURED":
        if usb_data_path.authored_map is not None or matching:
            raise ValueError("Unconfigured USB data-path rules cannot carry source rows")
        return None
    authored_map = usb_data_path.authored_map
    if authored_map is None:
        raise ValueError("Configured USB data-path runs require their authored map")
    map_sha256 = usb_data_path.map_sha256
    if map_sha256 is None or run.map_sha256 != map_sha256:
        raise ValueError("USB data-path source map must match the mapped run digest")
    if run.netlist_sha256 != report_netlist_sha256:
        raise ValueError("Mapped USB data-path run must match report netlist identity")
    if len(matching) != run.finding_count:
        raise ValueError("USB data-path source route must match the run finding count")
    if observed_netlist is None:
        if matching:
            raise ValueError("USB data-path findings require their observed netlist source")
    else:
        expected = usb_data_path_candidates(observed_netlist, usb_data_path)
        if matching != expected:
            raise ValueError(
                "USB data-path candidates must match the selected typed map and netlist"
            )

    return UsbDataPathCandidateReportSourceScan(
        authored_map=authored_map,
        observed_netlist=observed_netlist,
        map_sha256=map_sha256,
        netlist_sha256=run.netlist_sha256,
        requirement_count=run.requirement_count,
    )


def attach_usb_data_path_report_source_scan(
    mapped_check_runs: tuple[DesignLintMappedCheckRun, ...],
    candidates: Iterable[Candidate | UsbDataPathCandidate],
    report_netlist_sha256: Digest | None,
    usb_data_path: UsbDataPathCandidateInputs,
    observed_netlist: NetlistContract | None,
) -> tuple[DesignLintMappedCheckRun, ...]:
    """Attach the captured route to its one mapped USB execution record."""
    source_scan = capture_usb_data_path_report_source_scan(
        candidates,
        mapped_check_runs,
        report_netlist_sha256,
        usb_data_path,
        observed_netlist,
    )
    if source_scan is None:
        return mapped_check_runs
    found = False
    attached: list[DesignLintMappedCheckRun] = []
    for run in mapped_check_runs:
        if run.rule_id != RULE_ID:
            attached.append(run)
            continue
        if found:
            raise ValueError("Mapped USB data-path reports require one rule execution entry")
        found = True
        attached.append(
            DesignLintMappedCheckRun(
                rule_id=run.rule_id,
                status=run.status,
                mode=run.mode,
                map_sha256=run.map_sha256,
                netlist_sha256=run.netlist_sha256,
                requirement_count=run.requirement_count,
                finding_count=run.finding_count,
                reason=run.reason,
                usb_data_path_candidate_source_scan=source_scan,
            )
        )
    if not found:
        raise ValueError("Mapped USB data-path reports require one rule execution entry")
    return tuple(attached)


def usb_data_path_candidates_from_report_source_scan(
    source_scan: UsbDataPathCandidateReportSourceScan,
) -> tuple[Candidate, ...]:
    """Replay the canonical USB evaluator from retained authored and observed inputs."""
    if source_scan.observed_netlist is None:
        return ()
    return usb_data_path_candidates(
        source_scan.observed_netlist,
        UsbDataPathCandidateInputs(
            authored_map=source_scan.authored_map,
            map_sha256=source_scan.map_sha256,
        ),
    )
