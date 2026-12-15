"""Carry unanchored named power-output peer review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintReport
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connector_footprint_named_power_output_unanchored_open import (
    unanchored_named_power_output_open_netlist,
)
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_connector_peer_lint_project,
    run_connector_peer_lint_gate,
    set_connector_peer_rule_policy,
)

RULE_ID = "connector.footprint_named_power_output_open_outlier_unanchored"
PolicyDecision = Literal["block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_connector_peer_lint_project(tmp_path / "repository")


def _netlist(*, common_assignment: bool) -> bytes:
    if common_assignment:
        observed = unanchored_named_power_output_open_netlist(
            assignments=(
                ("BIAS_RAIL", "BIAS_RAIL"),
                ("PORT_ALPHA", "PORT_ALPHA"),
            )
        )
    else:
        observed = unanchored_named_power_output_open_netlist()
    return peer_pin_netlist_xml(observed).encode("utf-8")


def _report(
    project: Path,
    *,
    gate: ProjectGate,
    common_assignment: bool,
    output_name: str,
) -> DesignLintReport:
    return run_connector_peer_lint_gate(
        project,
        gate=gate,
        netlist=_netlist(common_assignment=common_assignment),
        output_name=output_name,
    )


def _finding(report: DesignLintReport) -> DesignLintFinding:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.evidence["pin_number"] == ("1",)
    assert finding.evidence["pin_function"] == ("BIAS_OUT",)
    assert finding.evidence["pin_electrical_type"] == ("power_out",)
    assert finding.evidence["assignments"] == ("J1.1=BIAS_RAIL", "J2.1=<unassigned>")
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_named_power_output_open_is_visible_by_default_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _report(
        synthetic_project,
        gate=gate,
        common_assignment=False,
        output_name=f"named-power-output-open-default-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_common_named_power_output_assignment_is_quiet_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _report(
        synthetic_project,
        gate=gate,
        common_assignment=True,
        output_name=f"named-power-output-common-assignment-{gate}",
    )

    assert tuple(item for item in report.findings if item.rule_id == RULE_ID) == ()


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_named_power_output_open_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _report(
            synthetic_project,
            gate="verify",
            common_assignment=False,
            output_name="named-power-output-ignore-baseline",
        )
        baseline_finding = _finding(baseline)
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=baseline_finding.fingerprint,
                reason="Synthetic project reviewed this exact open output contact",
            ),
        )

    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project gate policy selects {decision}",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        common_assignment=False,
        output_name=f"named-power-output-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == mode
    assert finding.disposition == disposition
