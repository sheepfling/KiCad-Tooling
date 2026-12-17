"""Check consistency of source-bound native DRC summaries and receipts."""

import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from kicad_tooling.hwrepo.pcb_drc_source_evidence import source_bound_drc_evidence
from tests.design_lint_fixtures.pcb_signal_path_source import source_bound_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("fault", ["returncode", "count", "status", "missing-count"])
def test_inconsistent_summary_cannot_establish_coverage(tmp_path: Path, fault: str) -> None:
    config, hashes, native, *_ = source_bound_fixture(tmp_path)
    path = native / "summary.json"
    summary = read_model(path, ValidationSummary)
    check = summary.checks["drc"]
    updates = {
        "returncode": {"returncode": 5, "status": "FAIL"},
        "count": {"findings": 1},
        "status": {"status": "FAIL"},
        "missing-count": {"findings": None},
    }
    check = check.model_copy(update=updates[fault])
    write_model(path, summary.model_copy(update={"checks": {**summary.checks, "drc": check}}))
    with pytest.raises(ValueError, match="Native DRC summary"):
        source_bound_drc_evidence(tmp_path, config, hashes, native)


def test_failed_drc_with_matching_findings_remains_usable(tmp_path: Path) -> None:
    config, hashes, native, *_ = source_bound_fixture(tmp_path)

    report_path = native / "drc.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["unconnected_items"] = [{"type": "unconnected_items", "severity": "error"}]
    report_path.write_text(json.dumps(report), encoding="utf-8")
    command_path = native / "drc.command.json"
    command = read_model(command_path, CommandEvidence)
    write_model(command_path, command.model_copy(update={"returncode": 5}))
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    check = summary.checks["drc"].model_copy(
        update={"status": "FAIL", "returncode": 5, "findings": 1}
    )
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "status": "FAIL",
                "checks": {**summary.checks, "drc": check},
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "drc.json": digest(report_path),
                    "drc.command.json": digest(command_path),
                },
            }
        ),
    )
    assert source_bound_drc_evidence(tmp_path, config, hashes, native).native_drc_sha256 == digest(
        report_path
    )


@pytest.mark.parametrize(
    "row",
    [None, {}, {"type": "", "severity": "error"}, {"type": "clearance", "severity": []}],
)
def test_malformed_finding_cannot_establish_coverage(tmp_path: Path, row: object) -> None:
    config, hashes, native, *_ = source_bound_fixture(tmp_path)
    report_path = native / "drc.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["violations"] = [row]
    report_path.write_text(json.dumps(report), encoding="utf-8")
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "artifacts_sha256": {**summary.artifacts_sha256, "drc.json": digest(report_path)}
            }
        ),
    )
    with pytest.raises(ValueError, match="malformed violations findings"):
        source_bound_drc_evidence(tmp_path, config, hashes, native)


def test_violation_exit_code_requires_a_reported_finding(tmp_path: Path) -> None:
    config, hashes, native, *_ = source_bound_fixture(tmp_path)
    command_path = native / "drc.command.json"
    command = read_model(command_path, CommandEvidence)
    write_model(command_path, command.model_copy(update={"returncode": 5}))
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    check = summary.checks["drc"].model_copy(update={"status": "FAIL", "returncode": 5})
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "checks": {**summary.checks, "drc": check},
                "artifacts_sha256": {
                    **summary.artifacts_sha256,
                    "drc.command.json": digest(command_path),
                },
            }
        ),
    )
    with pytest.raises(ValueError, match="violation exit code has no reported findings"):
        source_bound_drc_evidence(tmp_path, config, hashes, native)
