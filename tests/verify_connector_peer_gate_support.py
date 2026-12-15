"""Shared project-gate runner for connector peer design-lint regressions."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal
from unittest.mock import patch

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    CheckAllSummary,
    DesignLintIgnore,
    DesignLintReport,
    DesignLintRuleOverride,
    ProjectTestContract,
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

ProjectGate = Literal["verify", "check_all"]
RuleMode = Literal["review", "block", "off"]


def create_connector_peer_lint_project(path: Path) -> Path:
    """Create a public-template checkout with only connector lint evidence enabled."""
    project = create_connector_lint_project(path)
    clear_connectivity_expectations(project, design_lint=connector_lint_policy())
    return project


def set_connector_peer_rule_policy(
    project: Path,
    *,
    rule_id: str,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
    reason: str,
) -> None:
    """Write a focused connector peer decision into the synthetic project contract."""
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = connector_lint_policy(ignores=ignores)
    rules = policy.rules
    if mode is not None:
        rules = (
            *rules,
            DesignLintRuleOverride(rule_id=rule_id, mode=mode, reason=reason),
        )
    write_model(
        contract_path,
        contract.model_copy(update={"design_lint": policy.model_copy(update={"rules": rules})}),
    )


def run_connector_peer_lint_gate(
    project: Path,
    *,
    gate: ProjectGate,
    netlist: bytes,
    output_name: str,
) -> DesignLintReport:
    """Run one project gate with an exact synthetic native-netlist receipt."""
    netlist_sha256 = hashlib.sha256(netlist).hexdigest()

    if gate == "verify":

        def run_native(root: Path, request) -> CheckAllSummary:
            return synthetic_native_netlist(
                root,
                request.output,
                request.cli,
                request.project_ids or ("controller",),
                netlist,
            )

        with (
            runner_environment("10.0.0"),
            patch(
                "kicad_tooling.hwrepo.project_verification.run_native_project_check",
                side_effect=run_native,
            ),
        ):
            result = verify(project, "controller", depth="native", runner="local")
        assert result.status == "FAIL", result.error
        assert result.design_lint is not None
        report = result.design_lint
    else:

        def validate(root: Path, request: NativeProjectValidationRequest) -> ValidationSummary:
            synthetic_native_netlist(
                root,
                request.output.parent,
                request.cli,
                ("controller",),
                netlist,
            )
            return read_model(
                request.output.parent / "controller/summary.json",
                ValidationSummary,
            )

        with patch(
            "kicad_tooling.hwrepo.native_project_check.validate_project",
            side_effect=validate,
        ):
            result = check_all(
                project,
                project / "build" / output_name,
                "synthetic-kicad-cli",
                ["controller"],
            )
        assert result.status == "FAIL"
        output = project / "build" / output_name / "controller"
        summary = read_model(output / "summary.json", ValidationSummary)
        assert summary.checks["design_lint"].status == "FAIL"
        report = read_model(output / "design-lint.json", DesignLintReport)

    assert report.netlist_sha256 == netlist_sha256
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    return report
