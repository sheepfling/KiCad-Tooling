"""Carry connector comparison-scope review through both project gates."""

import hashlib
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.verify_component_peer_gate_support import run_component_peer_lint_gate
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    set_connector_peer_rule_policy,
)
from tests.verify_connector_scope_singleton_gate_support import (
    create_scope_singleton_project,
    scope_singleton_case,
)

RULE_ID = "connector.return_supply_scope_singleton"

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _report(
    project: Path,
    gate: ProjectGate,
    *,
    shared_scope: bool = False,
    incomplete: bool = False,
    name: str,
) -> DesignLintReport:
    observed, _ = scope_singleton_case(shared_scope=shared_scope, incomplete=incomplete)
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=name,
        require_peer_pin_coverage=False,
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "COMPLETE"
    assert (
        report.connector_coverage.interface_catalog_sha256
        == hashlib.sha256((project / "catalog/interfaces.json").read_bytes()).hexdigest()
    )
    assert (
        report.policy_sha256
        == hashlib.sha256(
            (project / "examples/projects/controller/tests/contract.json").read_bytes()
        ).hexdigest()
    )
    return report


def _findings(report: DesignLintReport):
    return tuple(item for item in report.findings if item.rule_id == RULE_ID)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_singleton_scope_reaches_project_gates(tmp_path: Path, gate: ProjectGate) -> None:
    _, reviews = scope_singleton_case()
    project = create_scope_singleton_project(tmp_path / "repository", reviews)
    findings = _findings(_report(project, gate, name=f"scope-singleton-{gate}"))
    assert len(findings) == 1
    finding = findings[0]
    assert (finding.mode, finding.disposition) == ("review", "OPEN")
    assert finding.evidence["isolated_references"] == ("J2",)
    assert finding.evidence["comparable_references"] == ("J1", "J2", "J3")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("incomplete", (False, True), ids=("shared-scope", "incomplete-scope"))
def test_scope_controls_are_quiet(tmp_path: Path, gate: ProjectGate, incomplete: bool) -> None:
    _, reviews = scope_singleton_case(shared_scope=True, incomplete=incomplete)
    project = create_scope_singleton_project(tmp_path / "repository", reviews)
    assert not _findings(
        _report(
            project, gate, shared_scope=True, incomplete=incomplete, name=f"scope-control-{gate}"
        )
    )


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("review", "review", "OPEN", id="project-review"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", None, "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_scope_review(
    tmp_path: Path,
    gate: ProjectGate,
    decision: str,
    mode: RuleMode | None,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    _, reviews = scope_singleton_case()
    project = create_scope_singleton_project(tmp_path / "repository", reviews)
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _report(project, "verify", name=f"scope-baseline-{gate}")
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_findings(baseline)[0].fingerprint,
                reason="Synthetic reviewed isolated interface.",
            ),
        )
    set_connector_peer_rule_policy(
        project, rule_id=RULE_ID, mode=mode, ignores=ignores, reason=f"Synthetic {decision} policy."
    )
    report = _report(project, gate, name=f"scope-{decision}-{gate}")
    findings = _findings(report)
    assert len(findings) == 1
    assert findings[0].mode == ("review" if mode is None else mode)
    assert findings[0].disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"
