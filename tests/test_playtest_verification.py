"""Exercise the native playtest's verified and review-required outcomes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.content_digest import digest_bytes
from kicad_tooling.playtest_verification import (
    VERIFY_REPORT_ADAPTER,
    DesignLintFinding,
    DiagnosisFinding,
    NativeVerificationReport,
    assess_native_verification,
)

pytestmark = pytest.mark.architecture
PROJECT_MANIFEST = "examples/projects/controller/project.json"
SCHEMATIC = "examples/projects/controller/kicad/controller.kicad_sch"


def _fixture(root: Path, *, lint_status: str = "REVIEW") -> NativeVerificationReport:
    run_directory = root / "build/diagnostics/playtest"
    summary_path = run_directory / "native/controller/summary.json"
    summary_path.parent.mkdir(parents=True)
    manifest_digest = "a" * 64
    schematic_digest = "b" * 64
    netlist_digest = "c" * 64
    checks = {
        name: {"status": "PASS"}
        for name in (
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
        )
    }
    checks["design_lint"] = {"status": "FAIL" if lint_status == "REVIEW" else "PASS"}
    native_status = "FAIL" if lint_status == "REVIEW" else "PASS"
    native_project_status = native_status
    source_files = {
        PROJECT_MANIFEST: manifest_digest,
        SCHEMATIC: schematic_digest,
    }
    native_summary = {
        "status": native_status,
        "source": {"clean": True, "files_sha256": source_files},
        "checks": checks,
    }
    summary_bytes = json.dumps(native_summary).encode("utf-8")
    summary_path.write_bytes(summary_bytes)
    project_result = {
        "id": "controller",
        "status": native_project_status,
        "summary": "controller/summary.json",
        "summary_sha256": digest_bytes(summary_bytes),
    }
    command_summary = {
        "schema_version": "2",
        "status": native_status,
        "projects": [project_result],
    }
    lint_findings: list[DesignLintFinding] = [{"rule_id": "pcb.schematic_pcb_value_mismatch"}]
    diagnosis_findings: list[DiagnosisFinding] = []
    if lint_status == "REVIEW":
        diagnosis_findings.append(
            {
                "code": "NATIVE_DESIGN_LINT",
                "severity": "BLOCKING",
                "action": "Review the source-bound findings.",
                "location": str(summary_path),
            }
        )
    document: object = {
        "schema_version": "1",
        "lane": "PROJECT_VERIFY",
        "project_id": "controller",
        "depth": "native",
        "runner": "container",
        "status": "FAIL" if lint_status == "REVIEW" else "PASS",
        "build_authorized": False,
        "run_directory": str(run_directory),
        "doctor": {
            "status": "PASS",
            "native_requested": True,
            "build_authorized": False,
            "checks": [
                {"id": "toolchain", "status": "PASS"},
                {
                    "id": "native-image",
                    "status": "PASS",
                    "observed": f"ghcr.io/kicad/kicad:10.0.0@sha256:{'d' * 64}",
                },
                {"id": "native-runner", "status": "PASS"},
            ],
        },
        "dependency_command": {"returncode": 0, "error": None},
        "native_command": {
            "returncode": 1 if lint_status == "REVIEW" else 0,
            "error": None,
            "stdout": json.dumps(command_summary),
        },
        "native": command_summary,
        "design_lint": {
            "status": lint_status,
            "build_authorized": False,
            "source_hashes": {SCHEMATIC: schematic_digest},
            "project_manifest_sha256": manifest_digest,
            "netlist_sha256": netlist_digest,
            "native_summary": str(summary_path),
            "native_status": native_status,
            "findings": lint_findings if lint_status == "REVIEW" else [],
        },
        "diagnosis": {
            "status": "NEEDS_WORK" if lint_status == "REVIEW" else "PASS",
            "build_authorized": False,
            "findings": diagnosis_findings,
        },
    }
    return VERIFY_REPORT_ADAPTER.validate_python(document, strict=True)


def test_source_bound_design_lint_review_is_a_valid_playtest_outcome(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    parsed = VERIFY_REPORT_ADAPTER.validate_python(report, strict=True)

    assessment = assess_native_verification(
        parsed,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "REVIEW_REQUIRED"
    assert assessment.reasons == ()
    assert assessment.verification_status == "FAIL"
    assert assessment.design_lint_status == "REVIEW"
    assert assessment.source_bound_file_count == 1
    assert assessment.design_lint_finding_count == 1
    summary_path = Path(report["design_lint"]["native_summary"] or "")
    assert assessment.native_summary_sha256 == digest_bytes(summary_path.read_bytes())
    assert dict(assessment.check_statuses)["design_lint"] == "FAIL"
    assert "native_command" in parsed and "doctor" in parsed


def test_source_bound_native_pass_is_a_valid_playtest_outcome(tmp_path: Path) -> None:
    report = _fixture(tmp_path, lint_status="PASS")

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "VERIFIED"
    assert assessment.reasons == ()
    assert assessment.verification_status == "PASS"
    summary_path = Path(report["design_lint"]["native_summary"] or "")
    assert assessment.native_summary_sha256 == digest_bytes(summary_path.read_bytes())


def test_review_is_invalid_when_a_different_native_check_failed(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    summary_path = report["design_lint"].get("native_summary")
    assert summary_path is not None
    summary = Path(summary_path)
    native_summary = json.loads(summary.read_text(encoding="utf-8"))
    native_summary["checks"]["drc"]["status"] = "FAIL"
    summary_bytes = json.dumps(native_summary).encode("utf-8")
    summary.write_bytes(summary_bytes)
    report["native"]["projects"][0]["summary_sha256"] = digest_bytes(summary_bytes)
    report["native_command"]["stdout"] = json.dumps(report["native"])

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "INVALID"
    assert any("besides design lint" in reason for reason in assessment.reasons)


def test_review_is_invalid_when_summary_bytes_change_after_capture(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    summary_path = Path(report["design_lint"]["native_summary"] or "")
    original = summary_path.read_bytes()
    summary_path.write_bytes(original + b" ")

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "INVALID"
    assert assessment.native_summary_sha256 == digest_bytes(original + b" ")
    assert any(
        "bytes differ from the native command receipt" in reason for reason in assessment.reasons
    )


def test_review_is_invalid_when_summary_is_a_symlink(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    summary_path = Path(report["design_lint"]["native_summary"] or "")
    target = summary_path.with_name("summary-copy.json")
    target.write_bytes(summary_path.read_bytes())
    summary_path.unlink()
    summary_path.symlink_to(target)

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "INVALID"
    assert any("regular file without symlinks" in reason for reason in assessment.reasons)


def test_review_is_invalid_when_summary_symlink_escapes_native_output(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    summary_path = Path(report["design_lint"]["native_summary"] or "")
    run_directory = Path(report["run_directory"])
    outside_summary = run_directory / "summary-copy.json"
    outside_summary.write_bytes(summary_path.read_bytes())
    summary_path.unlink()
    summary_path.symlink_to(outside_summary)

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "INVALID"
    assert any(
        "escaped the selected native output directory" in reason for reason in assessment.reasons
    )


def test_review_is_invalid_when_diagnostic_loses_its_actionable_blocker(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    report["diagnosis"]["findings"] = []

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "INVALID"
    assert any("actionable non-authorizing diagnosis" in reason for reason in assessment.reasons)


def test_review_is_invalid_when_source_hashes_do_not_match_native_capture(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    report["design_lint"]["source_hashes"][SCHEMATIC] = "e" * 64

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "INVALID"
    assert any("does not match native capture" in reason for reason in assessment.reasons)


def test_review_is_invalid_when_native_runner_command_failed(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    report["native_command"]["returncode"] = 125

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "INVALID"
    assert any("sole coherent native failure" in reason for reason in assessment.reasons)


def test_review_is_invalid_when_authorization_is_not_explicitly_denied(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    report["build_authorized"] = True

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "INVALID"
    assert any("deny build authorization" in reason for reason in assessment.reasons)


def test_review_is_invalid_when_native_summary_path_escapes_project(tmp_path: Path) -> None:
    report = _fixture(tmp_path)
    report["design_lint"]["native_summary"] = "/etc/passwd"

    assessment = assess_native_verification(
        report,
        project_root=tmp_path,
        project_manifest_path=PROJECT_MANIFEST,
    )

    assert assessment.outcome == "INVALID"
    assert any("escaped" in reason or "not bound" in reason for reason in assessment.reasons)
