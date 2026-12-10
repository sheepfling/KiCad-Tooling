"""Resolve source-bound STM32 pin-map coverage and merge its source hashes."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

from .contract_coach_models import ContractCoachReport
from .contracts import repo_path
from .design_lint_policy_indexes import (
    DesignLintPolicyIndexes,
    policy_indexes_for,
)
from .design_lint_policy_models import DesignLintPolicy
from .evidence import digest
from .model_primitives import Digest, RepositoryPath
from .netlist_contract_models import NetlistContract
from .netlist_pin_assignments import NetlistPinNetIndex, netlist_pin_net_index
from .source_state_models import SourceHashInventory
from .stm32_pin_map import (
    CubeMxDocument,
    parse_cubemx_ioc,
    stm32_pin_map_mismatches,
    stm32_pin_map_sha256,
    unmapped_stm32_devices,
)
from .stm32_pin_map_evidence_identity import stm32_pin_map_coverage_row_identity_issue
from .stm32_pin_map_models import (
    Stm32PinMapCoverageReport,
    Stm32PinMapCoverageResolution,
    Stm32PinMapMismatch,
)


def resolve_stm32_pin_map_coverage(
    coach: ContractCoachReport,
    policy: DesignLintPolicy,
    coverage: Stm32PinMapCoverageReport | None,
    *,
    current_ioc_source_hashes: SourceHashInventory | None = None,
    policy_indexes: DesignLintPolicyIndexes | None = None,
) -> Stm32PinMapCoverageResolution:
    """Apply the authored STM32 lint mode and bind IOC source hashes."""
    policy_indexes = policy_indexes_for(policy, policy_indexes)
    mode = policy_indexes.mode_for("mcu.stm32_cubemx_pin_map", "review")
    map_sha256 = stm32_pin_map_sha256(policy.stm32_pin_maps) if policy.stm32_pin_maps else None

    if mode == "off":
        return Stm32PinMapCoverageResolution(
            coverage=Stm32PinMapCoverageReport(
                status="DISABLED",
                mode="off",
                map_sha256=map_sha256,
            ),
            source_hashes=coach.source_hashes,
        )

    merge_coverage_source_hashes = True
    if coverage is None:
        if policy.stm32_pin_maps:
            coverage = Stm32PinMapCoverageReport(
                status="BLOCKED",
                mode=mode,
                map_sha256=map_sha256,
                issue="Source-bound CubeMX IOC contents were not supplied for the configured pin map",
            )
        else:
            coverage = _unmapped_or_unrequested_coverage(coach, mode)

    elif coverage.status in {"NOT_REQUESTED", "DISABLED"}:
        if policy.stm32_pin_maps:
            merge_coverage_source_hashes = False
            coverage = Stm32PinMapCoverageReport(
                status="BLOCKED",
                mode=mode,
                map_sha256=map_sha256,
                netlist_sha256=coach.netlist_sha256,
                ioc_source_hashes=coverage.ioc_source_hashes,
                issue="Configured STM32 pin map has no source-bound comparison coverage",
            )
        else:
            coverage = _unmapped_or_unrequested_coverage(coach, mode)

    if coverage.status in {"COMPLETE", "INCOMPLETE"}:
        binding_issue = _stm32_coverage_binding_issue(
            coach=coach,
            policy_map_sha256=map_sha256,
            expected_ioc_paths=frozenset(item.ioc_path for item in policy.stm32_pin_maps),
            current_ioc_source_hashes=current_ioc_source_hashes or {},
            coverage=coverage,
        )
        if binding_issue is not None:
            merge_coverage_source_hashes = False
            coverage = _blocked_stm32_coverage(coverage, mode=mode, issue=binding_issue)

    # A blocked record may retain source identity and a diagnosis, but its partial or
    # stale rows must never be translated into current findings.
    if coverage.status == "BLOCKED" and (
        coverage.mismatches
        or coverage.unmapped_devices
        or coverage.mapped_pin_count
        or coverage.excluded_pin_count
    ):
        coverage = _blocked_stm32_coverage(
            coverage,
            mode=mode,
            issue=coverage.issue or "STM32 pin-map coverage is blocked",
        )

    source_hashes: dict[RepositoryPath, Digest] = dict(coach.source_hashes)
    coverage_source_hashes: SourceHashInventory = (
        coverage.ioc_source_hashes if merge_coverage_source_hashes else {}
    )
    conflict_path = next(
        (
            source_path
            for source_path, source_sha256 in coverage_source_hashes.items()
            if source_path in source_hashes and source_hashes[source_path] != source_sha256
        ),
        None,
    )
    if conflict_path is not None:
        coverage = _blocked_stm32_coverage(
            coverage,
            mode=mode,
            issue=f"Conflicting source hashes for CubeMX input {conflict_path}",
        )
        return Stm32PinMapCoverageResolution(
            coverage=coverage,
            source_hashes=source_hashes,
        )

    for source_path, source_sha256 in coverage_source_hashes.items():
        source_hashes[source_path] = source_sha256
    return Stm32PinMapCoverageResolution(
        coverage=coverage,
        source_hashes=source_hashes,
    )


def _unmapped_or_unrequested_coverage(
    coach: ContractCoachReport,
    mode: Literal["review", "block", "off"],
) -> Stm32PinMapCoverageReport:
    if coach.observed is None or coach.netlist_sha256 is None:
        return Stm32PinMapCoverageReport()
    unmapped = unmapped_stm32_devices(coach.observed, (), netlist_sha256=coach.netlist_sha256)
    return Stm32PinMapCoverageReport(
        status="INCOMPLETE" if unmapped else "NOT_REQUESTED",
        mode=mode if unmapped else None,
        netlist_sha256=coach.netlist_sha256 if unmapped else None,
        unmapped_devices=unmapped,
    )


def _stm32_coverage_binding_issue(
    *,
    coach: ContractCoachReport,
    policy_map_sha256: str | None,
    expected_ioc_paths: frozenset[RepositoryPath],
    current_ioc_source_hashes: SourceHashInventory,
    coverage: Stm32PinMapCoverageReport,
) -> str | None:
    if coach.netlist_sha256 is None or coverage.netlist_sha256 != coach.netlist_sha256:
        return "STM32 pin-map coverage uses a different or unavailable native netlist hash"
    if coverage.map_sha256 != policy_map_sha256:
        return "STM32 pin-map coverage uses a different or unavailable authored map digest"
    reported_ioc_paths = frozenset(coverage.ioc_source_hashes)
    missing_ioc_paths = expected_ioc_paths - reported_ioc_paths
    if missing_ioc_paths:
        return (
            "STM32 pin-map coverage is missing scanned IOC source hashes for configured inputs: "
            f"{', '.join(sorted(missing_ioc_paths))}"
        )
    unexpected_ioc_paths = reported_ioc_paths - expected_ioc_paths
    if unexpected_ioc_paths:
        return (
            "STM32 pin-map coverage contains IOC source hashes outside the current authored map: "
            f"{', '.join(sorted(unexpected_ioc_paths))}"
        )
    if frozenset(current_ioc_source_hashes) != expected_ioc_paths:
        missing_current = expected_ioc_paths - frozenset(current_ioc_source_hashes)
        unexpected_current = frozenset(current_ioc_source_hashes) - expected_ioc_paths
        if missing_current:
            return (
                "Current STM32 source identity is missing for configured CubeMX inputs: "
                f"{', '.join(sorted(missing_current))}"
            )
        return (
            "Current STM32 source identity contains paths outside the authored pin map: "
            f"{', '.join(sorted(unexpected_current))}"
        )
    for source_path in sorted(expected_ioc_paths):
        current_sha256 = current_ioc_source_hashes.get(source_path)
        if current_sha256 is None:
            return f"Current STM32 source identity has no hash for CubeMX input: {source_path}"
        if coverage.ioc_source_hashes[source_path] != current_sha256:
            return f"CubeMX input does not match its current STM32 source identity: {source_path}"
    return stm32_pin_map_coverage_row_identity_issue(coverage)


def _blocked_stm32_coverage(
    coverage: Stm32PinMapCoverageReport,
    *,
    mode: Literal["review", "block", "off"],
    issue: str,
) -> Stm32PinMapCoverageReport:
    return Stm32PinMapCoverageReport(
        status="BLOCKED",
        mode=mode,
        map_sha256=coverage.map_sha256,
        netlist_sha256=coverage.netlist_sha256,
        ioc_source_hashes=coverage.ioc_source_hashes,
        issue=issue,
    )


def scan_stm32_pin_maps(
    root: Path,
    policy: DesignLintPolicy,
    observed: NetlistContract,
    netlist_sha256: str | None,
    *,
    policy_indexes: DesignLintPolicyIndexes | None = None,
) -> Stm32PinMapCoverageReport:
    """Read and hash project-local CubeMX files before comparing authored pin maps."""
    root = root.resolve()
    policy_indexes = policy_indexes_for(policy, policy_indexes)
    mode: Literal["review", "block", "off"] = policy_indexes.mode_for(
        "mcu.stm32_cubemx_pin_map",
        "review",
    )
    map_sha256 = stm32_pin_map_sha256(policy.stm32_pin_maps) if policy.stm32_pin_maps else None
    if mode == "off":
        return Stm32PinMapCoverageReport(
            status="DISABLED",
            mode=mode,
            map_sha256=map_sha256,
        )
    if netlist_sha256 is None:
        if policy.stm32_pin_maps:
            return Stm32PinMapCoverageReport(
                status="BLOCKED",
                mode=mode,
                map_sha256=map_sha256,
                issue="Source-bound native netlist hash is unavailable for STM32 pin-map review",
            )
        return Stm32PinMapCoverageReport()
    if not policy.stm32_pin_maps:
        unmapped = unmapped_stm32_devices(observed, (), netlist_sha256=netlist_sha256)
        return Stm32PinMapCoverageReport(
            status="INCOMPLETE" if unmapped else "NOT_REQUESTED",
            mode=mode if unmapped else None,
            netlist_sha256=netlist_sha256 if unmapped else None,
            unmapped_devices=unmapped,
        )

    source_hashes: dict[RepositoryPath, Digest] = {}
    documents: dict[str, CubeMxDocument] = {}
    mismatches: list[Stm32PinMapMismatch] = []
    pin_nets: NetlistPinNetIndex = netlist_pin_net_index(observed)
    try:
        for pin_map in policy.stm32_pin_maps:
            source_path = repo_path(root, pin_map.ioc_path)
            relative_path = source_path.relative_to(root).as_posix()
            before = digest(source_path)
            content = source_path.read_bytes()
            source_sha256 = hashlib.sha256(content).hexdigest()
            if before != source_sha256 or digest(source_path) != source_sha256:
                raise ValueError(f"CubeMX IOC changed while being read: {relative_path}")
            source_hashes[relative_path] = source_sha256
            document = documents.get(relative_path)
            if document is None:
                document = parse_cubemx_ioc(content)
                documents[relative_path] = document
            if document.issues:
                raise ValueError(
                    f"CubeMX IOC has unsupported or ambiguous pin assignments in "
                    f"{relative_path}: {document.issues[0]}"
                )
            mismatches.extend(
                stm32_pin_map_mismatches(
                    pin_map,
                    observed,
                    document,
                    ioc_sha256=source_sha256,
                    map_sha256=map_sha256 or "",
                    netlist_sha256=netlist_sha256,
                    pin_nets=pin_nets,
                )
            )
        mapped = tuple(item.reference for item in policy.stm32_pin_maps)
        unmapped = unmapped_stm32_devices(observed, mapped, netlist_sha256=netlist_sha256)
        return Stm32PinMapCoverageReport(
            status="INCOMPLETE" if unmapped else "COMPLETE",
            mode=mode,
            map_sha256=map_sha256,
            netlist_sha256=netlist_sha256,
            ioc_source_hashes=source_hashes,
            mapped_pin_count=sum(len(item.pins) for item in policy.stm32_pin_maps),
            excluded_pin_count=sum(len(item.exclusions) for item in policy.stm32_pin_maps),
            mismatches=tuple(mismatches),
            unmapped_devices=unmapped,
        )
    except (OSError, UnicodeError, ValueError) as exc:
        return Stm32PinMapCoverageReport(
            status="BLOCKED",
            mode=mode,
            map_sha256=map_sha256,
            netlist_sha256=netlist_sha256,
            ioc_source_hashes=source_hashes,
            issue=f"Could not compare the project STM32 pin map with source evidence: {exc}",
        )
