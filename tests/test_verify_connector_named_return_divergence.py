"""Carry named connector-return peer review through project verification gates."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal
from unittest.mock import patch

import pytest

from kicad_tooling.check_all import check_all
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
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
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connector_footprint_named_return_divergence import (
    named_return_divergence_netlist,
)
from tests.verify_design_lint_support import (
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    synthetic_native_netlist,
)
from tests.verify_support import runner_environment

RULE_ID = "connector.footprint_named_return_assignment_divergence"
ProjectGate = Literal["verify", "check_all"]
RuleMode = Literal["review", "block", "off"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    project = create_connector_lint_project(tmp_path / "repository")
    clear_connectivity_expectations(project, design_lint=connector_lint_policy())
    return project


def _netlist_xml(*, fault: bool) -> bytes:
    if fault:
        observed = named_return_divergence_netlist(
            assignments=(("RETURN_DOMAIN_A", "RETURN_DOMAIN_B"), ("ANCHOR_A", "ANCHOR_B"))
        )
    else:
        observed = named_return_divergence_netlist(
            assignments=(("RETURN_COMMON", "RETURN_COMMON"), ("ANCHOR_A", "ANCHOR_B"))
        )
    return peer_pin_netlist_xml(observed).encode("utf-8")


def _set_rule_policy(
    project: Path,
    *,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> None:
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = connector_lint_policy(ignores=ignores)
    rules = policy.rules
    if mode is not None:
        rules = (
            *rules,
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason=f"Synthetic return-domain project gate selects {mode}.",
            ),
        )
    write_model(
        contract_path,
        contract.model_copy(update={"design_lint": policy.model_copy(update={"rules": rules})}),
    )


def _run_gate(
    project: Path,
    *,
    gate: ProjectGate,
    fault: bool,
    output_name: str,
) -> DesignLintReport:
    netlist = _netlist_xml(fault=fault)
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


def _rule_findings(report: DesignLintReport) -> tuple[DesignLintFinding, ...]:
    return tuple(item for item in report.findings if item.rule_id == RULE_ID)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_named_return_split_is_visible_through_both_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    _set_rule_policy(synthetic_project, mode="review")
    report = _run_gate(
        synthetic_project,
        gate=gate,
        fault=True,
        output_name=f"named-return-{gate}-fault",
    )

    assert report.status == "REVIEW"
    findings = _rule_findings(report)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence["assignments"] == (
        "J1.1=RETURN_DOMAIN_A",
        "J2.1=RETURN_DOMAIN_B",
    )
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert "does not prove the nets should be joined" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_common_return_control_is_quiet_while_coverage_stays_open(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    _set_rule_policy(synthetic_project, mode="review")
    report = _run_gate(
        synthetic_project,
        gate=gate,
        fault=False,
        output_name=f"named-return-{gate}-control",
    )

    assert _rule_findings(report) == ()
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("catalog-default-review", None, "OPEN", id="catalog-default-review"),
        pytest.param("project-block", "block", "OPEN", id="project-block"),
        pytest.param("project-off", "off", "RULE_OFF", id="project-off"),
        pytest.param("exact-ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_return_peer_policy_is_respected_at_both_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: str,
    mode: RuleMode | None,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "exact-ignore":
        _set_rule_policy(synthetic_project, mode="review")
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            fault=True,
            output_name="named-return-ignore-baseline",
        )
        baseline_findings = _rule_findings(baseline)
        assert len(baseline_findings) == 1
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=baseline_findings[0].fingerprint,
                reason="Synthetic project reviewed this exact return-domain split.",
            ),
        )

    _set_rule_policy(synthetic_project, mode=mode, ignores=ignores)
    report = _run_gate(
        synthetic_project,
        gate=gate,
        fault=True,
        output_name=f"named-return-policy-{decision}-{gate}",
    )
    findings = _rule_findings(report)
    assert len(findings) == 1
    assert findings[0].mode == (mode or "review")
    assert findings[0].disposition == disposition
