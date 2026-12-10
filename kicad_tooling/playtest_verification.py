"""Classify native verification results used by the external-project playtest."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Literal, Required

from pydantic import TypeAdapter, ValidationError
from typing_extensions import TypedDict

from kicad_tooling.hwrepo.content_digest import digest_bytes
from kicad_tooling.hwrepo.contracts import read_regular_bytes
from kicad_tooling.hwrepo.model_primitives import Digest
from kicad_tooling.playtest_mcp import PlaytestReport


class VerificationCheck(TypedDict, total=False):
    """One doctor or native-summary check."""

    id: str
    status: Required[str]
    observed: str | None


class CommandReceipt(TypedDict, total=False):
    """Captured command state emitted by project verification."""

    returncode: Required[int]
    error: Required[str | None]
    stdout: str


class DesignLintFinding(TypedDict, total=False):
    """Design-lint finding fields retained by the native verification envelope."""

    rule_id: str | None
    severity: str | None
    path: str | None
    line: int | None
    message: str | None
    location: str | None


class DiagnosisFinding(TypedDict, total=False):
    """Fields used to validate an actionable non-authorizing diagnosis."""

    code: str
    severity: str
    action: str
    location: str
    observed: str
    guide: str


class VerificationDiagnosis(TypedDict, total=False):
    """Project diagnosis attached to a native verification report."""

    status: Required[str]
    build_authorized: Required[bool]
    findings: Required[list[DiagnosisFinding]]


class NativeDesignLint(TypedDict, total=False):
    """Source identity and review state reported by design lint."""

    status: Required[str]
    build_authorized: Required[bool]
    source_hashes: Required[dict[str, Digest]]
    project_manifest_sha256: Required[Digest | None]
    netlist_sha256: Required[Digest | None]
    native_summary: Required[str | None]
    native_status: Required[str | None]
    findings: Required[list[DesignLintFinding]]


class NativeDoctor(TypedDict, total=False):
    """Preflight results for the selected native toolchain and runner."""

    status: Required[str]
    native_requested: Required[bool]
    build_authorized: Required[bool]
    checks: Required[list[VerificationCheck]]


class NativeProjectReference(TypedDict, total=False):
    """Per-project status in the native all-project command summary."""

    id: Required[str]
    status: Required[str]
    summary: Required[str]
    summary_sha256: Required[Digest]


class NativeCommandSummary(TypedDict, total=False):
    """JSON emitted by the native all-project command."""

    schema_version: Required[Literal["2"]]
    status: Required[str]
    projects: Required[list[NativeProjectReference]]


class NativeSourceIdentity(TypedDict, total=False):
    """Source inventory retained by a native project summary."""

    clean: Required[bool]
    files_sha256: Required[dict[str, Digest]]


class NativeProjectSummary(TypedDict, total=False):
    """Native check statuses and source inventory for one selected project."""

    status: Required[str]
    source: Required[NativeSourceIdentity]
    checks: Required[dict[str, VerificationCheck]]


@dataclass(frozen=True, slots=True)
class NativeProjectSummaryCapture:
    """Typed native summary parsed from the exact bytes retained by its digest."""

    report: NativeProjectSummary
    sha256: Digest


class NativeVerificationReport(PlaytestReport, total=False):
    """Subset of the verification envelope needed for playtest acceptance."""

    schema_version: Required[str]
    lane: Required[str]
    project_id: Required[str]
    depth: Required[str]
    runner: Required[str]
    run_directory: Required[str]
    doctor: Required[NativeDoctor]
    dependency_command: Required[CommandReceipt]
    native_command: Required[CommandReceipt]
    native: Required[NativeCommandSummary]
    design_lint: Required[NativeDesignLint]
    diagnosis: Required[VerificationDiagnosis]


VERIFY_REPORT_ADAPTER = TypeAdapter(NativeVerificationReport)
NATIVE_COMMAND_SUMMARY_ADAPTER = TypeAdapter(NativeCommandSummary)
NATIVE_PROJECT_SUMMARY_ADAPTER = TypeAdapter(NativeProjectSummary)
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_IMAGE_DIGEST = re.compile(r"@sha256:[0-9a-f]{64}$")
_REQUIRED_NATIVE_CHECKS = frozenset(
    {
        "governance",
        "repository",
        "product_policy",
        "source_scope",
        "toolchain",
        "erc",
        "schematic_svg",
        "drc",
        "netlist",
        "pcb_svg",
        "source_unchanged",
        "design_lint",
    }
)


@dataclass(frozen=True, slots=True)
class NativeVerificationAssessment:
    """A verified result, an expected review state, or an invalid run."""

    outcome: Literal["VERIFIED", "REVIEW_REQUIRED", "INVALID"]
    reasons: tuple[str, ...]
    verification_status: str | None
    design_lint_status: str | None
    check_statuses: tuple[tuple[str, str], ...]
    source_file_count: int
    source_bound_file_count: int
    design_lint_finding_count: int
    native_summary_sha256: Digest | None = None


def _invalid(
    reasons: Iterable[str],
    *,
    verification_status: str | None = None,
    design_lint_status: str | None = None,
    check_statuses: tuple[tuple[str, str], ...] = (),
    source_file_count: int = 0,
    source_bound_file_count: int = 0,
    design_lint_finding_count: int = 0,
    native_summary_sha256: Digest | None = None,
) -> NativeVerificationAssessment:
    return NativeVerificationAssessment(
        "INVALID",
        tuple(reasons),
        verification_status,
        design_lint_status,
        check_statuses,
        source_file_count,
        source_bound_file_count,
        design_lint_finding_count,
        native_summary_sha256,
    )


def _safe_project_path(value: str) -> bool:
    path = PurePosixPath(value)
    return not path.is_absolute() and bool(path.parts) and ".." not in path.parts


def assess_native_verification(
    value: object,
    *,
    project_root: Path,
    project_manifest_path: str,
) -> NativeVerificationAssessment:
    """Accept only a source-bound native pass or an actionable lint review.

    A native review can be a successful playtest outcome when every native
    check except design lint passed, the lint report is bound to the captured
    source inventory, and diagnosis identifies the non-authorizing blocker.
    """
    try:
        report = VERIFY_REPORT_ADAPTER.validate_python(value, strict=True)
    except ValidationError as exc:
        return _invalid([f"Verification report shape is invalid: {str(exc).splitlines()[0]}"])

    reasons: list[str] = []
    missing_check: VerificationCheck = {"status": ""}
    verification_status = report.get("status")
    design_lint = report.get("design_lint", {})
    design_lint_status = design_lint.get("status")
    finding_count = len(design_lint.get("findings", []))

    if report.get("project_id") != "controller":
        reasons.append("Verification did not cover the selected controller project.")
    if report.get("depth") != "native" or report.get("runner") != "container":
        reasons.append("Verification did not use the requested native container lane.")
    if report.get("build_authorized") is not False:
        reasons.append("Verification did not explicitly deny build authorization.")

    doctor = report.get("doctor", {})
    if doctor.get("status") != "PASS" or doctor.get("native_requested") is not True:
        reasons.append("Native toolchain preflight did not pass for a requested native run.")
    if doctor.get("build_authorized") is not False:
        reasons.append("Native toolchain preflight did not deny build authorization.")
    doctor_checks = {item.get("id"): item for item in doctor.get("checks", [])}
    for check_id in ("toolchain", "native-image", "native-runner"):
        if doctor_checks.get(check_id, missing_check).get("status") != "PASS":
            reasons.append(f"Native preflight check {check_id!r} did not pass.")
    image = doctor_checks.get("native-image", missing_check).get("observed")
    if image is None or _IMAGE_DIGEST.search(image) is None:
        reasons.append("Native preflight did not identify a digest-pinned image.")

    dependency = report.get("dependency_command", {})
    if dependency.get("returncode") != 0 or dependency.get("error") is not None:
        reasons.append("Native dependency preparation did not complete successfully.")

    native_command = report.get("native_command", {})
    try:
        command_summary = NATIVE_COMMAND_SUMMARY_ADAPTER.validate_json(
            native_command.get("stdout", ""), strict=True
        )
    except ValidationError as exc:
        return _invalid(
            [*reasons, f"Native command summary is invalid: {str(exc).splitlines()[0]}"],
            verification_status=verification_status,
            design_lint_status=design_lint_status,
            design_lint_finding_count=finding_count,
        )

    native = report.get("native", {})
    if native.get("status") != command_summary.get("status"):
        reasons.append("Parsed native status disagrees with the captured command summary.")
    if native.get("projects") != command_summary.get("projects"):
        reasons.append("Parsed native project results disagree with the captured command summary.")
    project_id = report.get("project_id", "")
    project_results = [
        item for item in command_summary.get("projects", []) if item.get("id") == project_id
    ]
    if len(project_results) != 1:
        return _invalid(
            [*reasons, "Native command summary does not identify exactly one selected project."],
            verification_status=verification_status,
            design_lint_status=design_lint_status,
            design_lint_finding_count=finding_count,
        )
    project_result = project_results[0]
    summary_relative = project_result.get("summary", "")
    if not summary_relative or not _safe_project_path(summary_relative):
        reasons.append("Native command summary path is absent or outside project-relative scope.")

    run_directory = report.get("run_directory", "")
    design_lint_summary = design_lint.get("native_summary") or ""
    observed_summary_path = Path(design_lint_summary)
    try:
        root = project_root.resolve(strict=True)
        run_path = Path(run_directory).resolve(strict=True)
        native_output = (run_path / "native").resolve(strict=True)
        expected_summary = (native_output / summary_relative).resolve(strict=True)
        observed_summary = observed_summary_path.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return _invalid(
            [*reasons, "Native summary path is missing or cannot be resolved."],
            verification_status=verification_status,
            design_lint_status=design_lint_status,
            design_lint_finding_count=finding_count,
        )
    if not run_path.is_relative_to(root) or not expected_summary.is_relative_to(root):
        reasons.append("Native summary path escaped the selected project checkout.")
    if not native_output.is_relative_to(run_path):
        reasons.append("Native summary directory escaped the selected run directory.")
    if not expected_summary.is_relative_to(native_output):
        reasons.append("Native project summary escaped the selected native output directory.")
    if observed_summary != expected_summary:
        reasons.append("Design lint is not bound to the selected native project summary.")
    if reasons:
        return _invalid(
            reasons,
            verification_status=verification_status,
            design_lint_status=design_lint_status,
            design_lint_finding_count=finding_count,
        )
    try:
        summary_capture = capture_native_project_summary(observed_summary_path)
    except (OSError, ValueError, ValidationError) as exc:
        return _invalid(
            [*reasons, f"Native project summary cannot be admitted: {exc}"],
            verification_status=verification_status,
            design_lint_status=design_lint_status,
            design_lint_finding_count=finding_count,
        )

    summary_document = summary_capture.report
    if summary_capture.sha256 != project_result["summary_sha256"]:
        reasons.append("Native project summary bytes differ from the native command receipt.")

    source = summary_document.get("source", {})
    source_files = source.get("files_sha256", {})
    source_file_count = len(source_files)
    if source.get("clean") is not True or not source_files:
        reasons.append("Native project summary has no clean, nonempty source inventory.")
    if not _safe_project_path(project_manifest_path):
        reasons.append("Selected project manifest path is not repository-relative.")
    elif source_files.get(project_manifest_path) != design_lint.get("project_manifest_sha256"):
        reasons.append("Design lint project manifest digest disagrees with native source evidence.")

    source_hashes = design_lint.get("source_hashes", {})
    source_bound_count = 0
    if not source_hashes:
        reasons.append("Design lint retained no source hashes.")
    for path, digest in source_hashes.items():
        if not _safe_project_path(path) or _DIGEST.fullmatch(digest) is None:
            reasons.append("Design lint contains an invalid source path or digest.")
            continue
        if source_files.get(path) != digest:
            reasons.append(f"Design lint source digest for {path!r} does not match native capture.")
        else:
            source_bound_count += 1
    for path, digest in source_files.items():
        if not _safe_project_path(path) or _DIGEST.fullmatch(digest) is None:
            reasons.append("Native summary contains an invalid source path or digest.")
            break
    if _DIGEST.fullmatch(design_lint.get("netlist_sha256") or "") is None:
        reasons.append("Design lint did not retain a valid netlist digest.")

    checks = summary_document.get("checks", {})
    check_statuses = tuple(sorted((name, item.get("status", "")) for name, item in checks.items()))
    missing_checks = sorted(_REQUIRED_NATIVE_CHECKS - checks.keys())
    if missing_checks:
        reasons.append(f"Native project summary is missing checks: {', '.join(missing_checks)}.")
    non_lint_failures = sorted(
        name for name, status in check_statuses if name != "design_lint" and status != "PASS"
    )
    if non_lint_failures:
        reasons.append(
            f"Native checks besides design lint did not pass: {', '.join(non_lint_failures)}."
        )
    if design_lint.get("build_authorized") is not False:
        reasons.append("Design lint did not explicitly deny build authorization.")
    if design_lint.get("native_status") != summary_document.get("status"):
        reasons.append("Design lint and native project summary statuses disagree.")

    if reasons:
        return _invalid(
            reasons,
            verification_status=verification_status,
            design_lint_status=design_lint_status,
            check_statuses=check_statuses,
            source_file_count=source_file_count,
            source_bound_file_count=source_bound_count,
            design_lint_finding_count=finding_count,
            native_summary_sha256=summary_capture.sha256,
        )

    command_returncode = native_command.get("returncode")
    if design_lint_status == "PASS":
        if (
            verification_status == "PASS"
            and command_summary.get("status") == "PASS"
            and project_result.get("status") == "PASS"
            and command_returncode == 0
            and all(status == "PASS" for _, status in check_statuses)
        ):
            diagnosis = report.get("diagnosis", {})
            if any(
                item.get("code") == "NATIVE_DESIGN_LINT" for item in diagnosis.get("findings", [])
            ):
                return _invalid(
                    ["Diagnosis still reports a blocking native design-lint review."],
                    verification_status=verification_status,
                    design_lint_status=design_lint_status,
                    check_statuses=check_statuses,
                    source_file_count=source_file_count,
                    source_bound_file_count=source_bound_count,
                    design_lint_finding_count=finding_count,
                    native_summary_sha256=summary_capture.sha256,
                )
            return NativeVerificationAssessment(
                "VERIFIED",
                (),
                verification_status,
                design_lint_status,
                check_statuses,
                source_file_count,
                source_bound_count,
                finding_count,
                summary_capture.sha256,
            )
        reasons.append("Native pass state is not consistent across the verification receipts.")
    elif design_lint_status == "REVIEW":
        if (
            verification_status == "FAIL"
            and command_summary.get("status") == "FAIL"
            and project_result.get("status") == "FAIL"
            and command_returncode == 1
            and checks.get("design_lint", missing_check).get("status") == "FAIL"
            and finding_count > 0
        ):
            diagnosis = report.get("diagnosis", {})
            blockers = [
                item
                for item in diagnosis.get("findings", [])
                if item.get("code") == "NATIVE_DESIGN_LINT"
                and item.get("severity") == "BLOCKING"
                and bool(item.get("action"))
                and item.get("location") == design_lint_summary
            ]
            if (
                diagnosis.get("status") == "NEEDS_WORK"
                and diagnosis.get("build_authorized") is False
                and blockers
            ):
                return NativeVerificationAssessment(
                    "REVIEW_REQUIRED",
                    (),
                    verification_status,
                    design_lint_status,
                    check_statuses,
                    source_file_count,
                    source_bound_count,
                    finding_count,
                    summary_capture.sha256,
                )
            reasons.append("Review result lacks its actionable non-authorizing diagnosis.")
        else:
            reasons.append("Design-lint review is not the sole coherent native failure state.")
    else:
        reasons.append(f"Unsupported design-lint status {design_lint_status!r}.")

    return _invalid(
        reasons,
        verification_status=verification_status,
        design_lint_status=design_lint_status,
        check_statuses=check_statuses,
        source_file_count=source_file_count,
        source_bound_file_count=source_bound_count,
        design_lint_finding_count=finding_count,
        native_summary_sha256=summary_capture.sha256,
    )


def capture_native_project_summary(path: Path) -> NativeProjectSummaryCapture:
    """Validate and digest one stable capture of the linked native summary."""
    captured = read_regular_bytes(path)
    return NativeProjectSummaryCapture(
        report=NATIVE_PROJECT_SUMMARY_ADAPTER.validate_json(captured.content, strict=True),
        sha256=digest_bytes(captured.content),
    )
