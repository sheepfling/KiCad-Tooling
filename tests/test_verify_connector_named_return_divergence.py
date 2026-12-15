"""Carry named connector-return peer review through project verification gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintReport,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connector_footprint_named_return_divergence import (
    named_return_divergence_netlist,
)
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_connector_peer_lint_project,
    run_connector_peer_lint_gate,
    set_connector_peer_rule_policy,
)

RULE_ID = "connector.footprint_named_return_assignment_divergence"
pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_connector_peer_lint_project(tmp_path / "repository")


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
    set_connector_peer_rule_policy(
        project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic return-domain project gate selects {mode}.",
    )


def _run_gate(
    project: Path,
    *,
    gate: ProjectGate,
    fault: bool,
    output_name: str,
) -> DesignLintReport:
    return run_connector_peer_lint_gate(
        project,
        gate=gate,
        netlist=_netlist_xml(fault=fault),
        output_name=output_name,
    )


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
