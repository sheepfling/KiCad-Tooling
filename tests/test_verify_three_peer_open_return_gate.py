"""Carry a three-peer open-return finding through verify and project CI."""

from __future__ import annotations

import hashlib
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.models import (
    DesignLintReport,
    ValidationSummary,
)
from kicad_tooling.hwrepo.native_project_validation_models import NativeProjectValidationRequest
from kicad_tooling.verify import verify
from tests.verify_design_lint_support import (
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    synthetic_native_netlist,
)
from tests.verify_support import runner_environment

RULE_ID = "connector.repeated_pin_function"
FIXTURE_ROOT = Path(__file__).parent / "fixtures/design_lint/connector-three-peer-open-return-gate"
FIXTURE_HASHES = {
    "control": "e2075a49a68c66d4875cfbc6071eee869e93fff4e1ad468548fd344f02a5db91",
    "fault": "a566a78c6109e5e5905dfa145dca5d5c0bd0dc16aba26b57f94ca03b7d7d570f",
}

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]


def _run_verify(root: Path, netlist_xml: bytes):
    def run_native(project_root: Path, request):
        return synthetic_native_netlist(
            project_root,
            request.output,
            request.cli,
            request.project_ids or (),
            netlist_xml,
        )

    with (
        runner_environment("10.0.0"),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check",
            side_effect=run_native,
        ),
    ):
        return verify(root, "controller", depth="native", runner="local")


def _run_ci(root: Path, output_name: str, netlist_xml: bytes):
    def validate(project_root: Path, request: NativeProjectValidationRequest) -> ValidationSummary:
        synthetic_native_netlist(
            project_root,
            request.output.parent,
            request.cli,
            ("controller",),
            netlist_xml,
        )
        return read_model(
            request.output.parent / "controller/summary.json",
            ValidationSummary,
        )

    with patch(
        "kicad_tooling.hwrepo.native_project_check.validate_project",
        side_effect=validate,
    ):
        return check_all(
            root,
            root / "build" / output_name,
            "synthetic-kicad-cli",
            ["controller"],
        )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("case", "expected_evidence"),
    (
        pytest.param(
            "fault",
            {"J1.1": ("GND",), "J2.1": ("GND",), "J3.1": ()},
            id="two-returns-assigned-one-open",
        ),
        pytest.param("control", None, id="common-return-control"),
    ),
)
def test_three_peer_open_return_gate_finding_reaches_verify_and_ci(
    tmp_path: Path,
    case: str,
    expected_evidence: dict[str, tuple[str, ...]] | None,
) -> None:
    source = (FIXTURE_ROOT / f"{case}-netlist.xml").read_bytes()
    assert hashlib.sha256(source).hexdigest() == FIXTURE_HASHES[case]

    project = create_connector_lint_project(tmp_path / "repository")
    clear_connectivity_expectations(project, design_lint=connector_lint_policy())
    result = _run_verify(project, source)

    assert result.status == "FAIL"
    assert result.design_lint is not None
    assert result.design_lint.connector_coverage is not None
    assert result.design_lint.connector_coverage.status == "UNDECLARED"
    assert result.design_lint.netlist_sha256 == FIXTURE_HASHES[case]
    verify_findings = tuple(item for item in result.design_lint.findings if item.rule_id == RULE_ID)
    if expected_evidence is None:
        assert not verify_findings
    else:
        assert len(verify_findings) == 1
        assert dict(verify_findings[0].evidence) == expected_evidence
        assert verify_findings[0].mode == "review"
        assert verify_findings[0].disposition == "OPEN"

    ci = _run_ci(project, f"three-peer-open-return-{case}", source)
    assert ci.status == "FAIL"
    summary = read_model(
        project / f"build/three-peer-open-return-{case}/controller/summary.json",
        ValidationSummary,
    )
    assert summary.checks["design_lint"].status == "FAIL"
    report = read_model(
        project / f"build/three-peer-open-return-{case}/controller/design-lint.json",
        DesignLintReport,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert report.netlist_sha256 == FIXTURE_HASHES[case]
    ci_findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert tuple(dict(item.evidence) for item in ci_findings) == (
        () if expected_evidence is None else (expected_evidence,)
    )
