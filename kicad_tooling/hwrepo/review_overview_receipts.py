"""Assess selected engineering receipts without executing their source workflows."""

from __future__ import annotations

from pathlib import Path

from .contracts import repo_path
from .findings_view_models import FindingsViewReport
from .native_project_validation_models import ValidationSummary
from .native_summary_binding import validate_native_toolchain
from .parts_receipts import read_parts_output_manifest
from .project_models import ProjectKind
from .project_source_hashes import compare_source_inventory_freshness
from .purchasing_models import PurchasingReport
from .report_receipt_access import (
    bind_report_receipt_directory,
    read_report_receipt,
    selected_report_receipt_path,
)
from .review_overview_evidence import (
    ReviewContext,
    checked_link,
    dependency_issue,
)
from .review_overview_models import OverviewItem, OverviewKind, OverviewLink
from .review_overview_receipt_integrity import receipt_artifact_integrity
from .review_overview_result import receipt_result as _result
from .review_overview_simulation_receipt import inspect_simulation_receipt
from .review_overview_verification import inspect_verification
from .source_state_models import SourceHashComparisonMode
from .three_d_models import ThreeDReport


def _native(context: ReviewContext, path: Path) -> OverviewItem:
    receipt = read_report_receipt(path, ValidationSummary)
    report = receipt.report
    checksum = receipt.sha256
    if report.project_id != context.project_id or report.project_kind != context.config.kind:
        raise ValueError("Native receipt identifies a different project or design kind")
    stale: list[str] = []
    unknown: list[str] = []
    source = report.checks.get("source_scope")
    unchanged = report.checks.get("source_unchanged")
    source_hashes = dict(source.source_hashes) if source is not None else {}
    if source is None or unchanged is None or not source_hashes:
        unknown.append("Native receipt has no complete source-scope binding.")
    elif source.status != "PASS" or unchanged.status != "PASS":
        stale.append("Native source scope or unchanged check did not pass.")
    elif unchanged.source_hashes != source_hashes:
        stale.append("Native source-scope and source-unchanged inventories differ.")
    else:
        freshness = compare_source_inventory_freshness(
            context.root,
            context.source_hashes,
            source_hashes,
            mode=SourceHashComparisonMode.EXACT_INVENTORY,
        )
        if freshness.message is not None:
            stale.append(freshness.message)
    if context.toolchains_catalog_source is None:
        unknown.append("Current project toolchain-catalog identity is unavailable.")
    else:
        try:
            validate_native_toolchain(
                report,
                context.config,
                context.toolchains_catalog_source,
            )
        except ValueError as exc:
            stale.append(str(exc))
    artifact_stale, artifact_unknown = receipt_artifact_integrity(
        context, path, dict(report.artifacts_sha256)
    )
    stale.extend(artifact_stale)
    unknown.extend(artifact_unknown)
    links: list[OverviewLink] = []
    notes: list[str] = []
    for check_name, label in (("schematic_svg", "Schematic"), ("pcb_svg", "PCB")):
        required = (
            context.config.kind is not ProjectKind.PCB_ONLY
            if check_name == "schematic_svg"
            else context.config.kind in {ProjectKind.PCB, ProjectKind.PCB_ONLY}
        )
        check = report.checks.get(check_name)
        if required and (check is None or check.status != "PASS" or not check.files):
            notes.append(f"{label} drawing is not available from a passing native export.")
        if check is None or check.status != "PASS":
            continue
        for name in check.files:
            expected = report.artifacts_sha256.get(name)
            if expected is None or not name.endswith(".svg"):
                stale.append(f"{label} drawing is not bound to a native SVG: {name}")
                continue
            link = checked_link(
                context, repo_path(path.parent, name), f"{label}: {Path(name).name}", expected
            )
            if link is not None:
                links.append(link)
    return _result(
        context,
        "native",
        path,
        checksum,
        report.status,
        source_hashes=source_hashes,
        source_commit=report.checked_commit,
        links=tuple(links),
        stale=tuple(stale),
        unknown=tuple(unknown),
        notes=tuple(notes),
    )


def _findings(context: ReviewContext, path: Path) -> OverviewItem:
    receipt = read_report_receipt(path, FindingsViewReport)
    report = receipt.report
    checksum = receipt.sha256
    if (
        report.project_id != context.project_id
        or not bind_report_receipt_directory(
            context.root, report.output_directory, path.parent
        ).matches
    ):
        raise ValueError("Findings receipt has a different project or output directory")
    stale: list[str] = []
    unknown: list[str] = []
    if report.source_hashes:
        freshness = compare_source_inventory_freshness(
            context.root,
            context.source_hashes,
            report.source_hashes,
            mode=SourceHashComparisonMode.EXACT_INVENTORY,
        )
        if freshness.message is not None:
            stale.append(freshness.message)
    else:
        unknown.append("Findings receipt has no source hashes.")
    for value, expected in (
        (report.native_summary, report.native_summary_sha256),
        (report.lint_report, report.lint_report_sha256),
    ):
        if value is not None and expected is not None:
            issue = dependency_issue(context, value, expected)
            if issue:
                stale.append(issue)
    if not any("Referenced receipt" in issue for issue in stale):
        try:
            native_path = selected_report_receipt_path(
                context.root, Path(report.native_summary), "summary.json"
            )
            native = _native(context, native_path)
            if native.freshness != "CURRENT":
                stale.append(
                    "Underlying native receipt is no longer current: " + "; ".join(native.issues)
                )
        except (OSError, ValueError):
            stale.append("Underlying native receipt could not be rechecked.")
    artifact_stale, artifact_unknown = receipt_artifact_integrity(
        context, path, dict(report.artifacts_sha256)
    )
    stale.extend(artifact_stale)
    unknown.extend(artifact_unknown)
    index = checked_link(
        context,
        path.parent / "index.html",
        "Open findings explorer",
        report.artifacts_sha256.get("index.html"),
    )
    if index is None:
        stale.append("Findings explorer page changed or is missing.")
    return _result(
        context,
        "findings",
        path,
        checksum,
        f"Native {report.native_status}; lint {report.lint_status}",
        source_hashes=dict(report.source_hashes),
        links=(index,) if index is not None else (),
        stale=tuple(stale),
        unknown=tuple(unknown),
        notes=report.issues,
    )


def _parts(context: ReviewContext, path: Path) -> OverviewItem:
    receipt = read_report_receipt(path, PurchasingReport)
    report = receipt.report
    checksum = receipt.sha256
    if (
        report.project_id != context.project_id
        or not bind_report_receipt_directory(context.root, report.receipt_dir, path.parent).matches
    ):
        raise ValueError("Parts receipt has a different project or output directory")
    stale: list[str] = []
    unknown: list[str] = []
    if report.source_hashes:
        freshness = compare_source_inventory_freshness(
            context.root,
            context.source_hashes,
            report.source_hashes,
            mode=SourceHashComparisonMode.EXACT_INVENTORY,
        )
        if freshness.message is not None:
            stale.append(freshness.message)
    else:
        unknown.append("Parts receipt has no source hashes.")
    if report.input_hashes:
        freshness = compare_source_inventory_freshness(
            context.root,
            context.source_hashes,
            report.input_hashes,
            mode=SourceHashComparisonMode.EXPECTED_PATHS,
        )
        if freshness.message is not None:
            stale.append(freshness.message)
    else:
        unknown.append("Parts receipt has no input hashes.")
    if report.netlist_sha256:
        if (
            checked_link(
                context, path.parent / "netlist.xml", "Retained netlist", report.netlist_sha256
            )
            is None
        ):
            stale.append("Retained parts netlist changed or is missing.")
    else:
        unknown.append("Parts receipt has no retained netlist hash.")
    manifest_path = path.parent / "parts-artifacts.json"
    manifest_present = manifest_path.exists() or manifest_path.is_symlink()
    recorded: dict[str, str] = {}
    if manifest_present:
        try:
            manifest = read_parts_output_manifest(path.parent, checksum)
        except (OSError, ValueError):
            stale.append("Parts output manifest is invalid or no longer binds the report.")
        else:
            if manifest is not None:
                recorded = dict(manifest.artifacts_sha256)
                artifact_stale, artifact_unknown = receipt_artifact_integrity(
                    context, path, recorded
                )
                stale.extend(artifact_stale)
                unknown.extend(artifact_unknown)
                for name in ("index.html", "report.txt", *report.artifacts):
                    if name not in recorded:
                        stale.append(f"Parts output has no recorded hash: {name}")
    else:
        unknown.append(
            "Parts HTML and CSV outputs have no saved artifact hashes; links are snapshot-only."
        )
    links: list[OverviewLink] = []
    for name, label in (
        ("index.html", "Open parts checklist"),
        *((item, item) for item in report.artifacts),
    ):
        if manifest_present and name not in recorded:
            continue
        link = checked_link(context, path.parent / name, label, recorded.get(name))
        if link is None:
            if not manifest_present:
                stale.append(f"Parts output changed or is missing: {name}")
        else:
            links.append(link)
    return _result(
        context,
        "parts",
        path,
        checksum,
        report.status,
        source_hashes=dict(report.source_hashes),
        links=tuple(links),
        stale=tuple(stale),
        unknown=tuple(unknown),
        notes=report.issues,
    )


def _three_d(context: ReviewContext, path: Path) -> OverviewItem:
    receipt = read_report_receipt(path, ThreeDReport)
    report = receipt.report
    checksum = receipt.sha256
    if (
        report.project_id != context.project_id
        or not bind_report_receipt_directory(
            context.root, report.run_directory, path.parent
        ).matches
    ):
        raise ValueError("3D receipt has a different project or output directory")
    stale: list[str] = []
    unknown: list[str] = []
    expected_board = Path(context.config.project).with_suffix(".kicad_pcb").as_posix()
    if report.board is not None and report.board != expected_board:
        stale.append("3D receipt refers to a different board source.")
    elif report.mode == "generate" and report.board is None:
        unknown.append("3D export has no recorded board source path.")
    if report.source_sha256:
        freshness = compare_source_inventory_freshness(
            context.root,
            context.source_hashes,
            report.source_sha256,
            mode=SourceHashComparisonMode.EXPECTED_PATHS,
        )
        if freshness.message is not None:
            stale.append(freshness.message)
    else:
        unknown.append("3D receipt has no source hashes.")
    if report.toolchain_id is None or report.kicad_version is None:
        unknown.append("3D receipt has no exact toolchain identity.")
    elif (
        report.toolchain_id != context.config.toolchain_id
        or report.kicad_version != context.config.kicad_version
    ):
        stale.append("3D toolchain identity differs from the current project.")
    artifact_stale, artifact_unknown = receipt_artifact_integrity(
        context, path, dict(report.artifacts_sha256)
    )
    stale.extend(artifact_stale)
    unknown.extend(artifact_unknown)
    links = tuple(
        link
        for name, label in (
            ("index.html", "Open 3D gallery"),
            ("board.glb", "Board GLB"),
            ("board.step", "Board STEP"),
        )
        if (expected := report.artifacts_sha256.get(name)) is not None
        if (link := checked_link(context, path.parent / name, label, expected)) is not None
    )
    return _result(
        context,
        "three_d",
        path,
        checksum,
        report.status,
        source_hashes=dict(report.source_sha256),
        links=links,
        stale=tuple(stale),
        unknown=tuple(unknown),
        notes=(f"Model coverage: {report.models.status if report.models else 'NOT_RUN'}",),
    )


def inspect_receipt(context: ReviewContext, kind: OverviewKind, path: Path) -> OverviewItem:
    """Contain malformed or obsolete receipts to their own overview card."""
    relative = path.relative_to(context.root).as_posix()
    if not path.is_file():
        return OverviewItem(
            kind=kind,
            selected_path=relative,
            status="MISSING",
            freshness="MISSING",
            issues=(f"Selected receipt is missing: {relative}",),
        )
    handlers = {
        "native": _native,
        "findings": _findings,
        "parts": _parts,
        "three_d": _three_d,
        "simulation": inspect_simulation_receipt,
        "verification": inspect_verification,
    }
    try:
        return handlers[kind](context, path)
    except (OSError, ValueError, TypeError) as exc:
        return OverviewItem(
            kind=kind,
            selected_path=relative,
            status="UNAVAILABLE",
            freshness="UNAVAILABLE",
            issues=(f"Selected receipt could not be inspected: {exc}",),
        )
