"""Carry default named power-input peer review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintReport
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.connector_footprint_peer_support import peer_netlist
from tests.design_lint_fixtures.connector_footprint_named_power_input_unanchored_open import (
    unanchored_named_power_input_open_netlist,
)
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_connector_peer_lint_project,
    run_connector_peer_lint_gate,
    set_connector_peer_rule_policy,
)

RULE_ID = "connector.footprint_named_power_input_open_outlier_unanchored"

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


def _netlist_xml(*, fault: bool) -> bytes:
    if fault:
        observed = unanchored_named_power_input_open_netlist()
    else:
        observed = peer_netlist(
            assignments=(("BIAS_RAIL", "BIAS_RAIL"), ("CHANNEL_IO", "CHANNEL_IO")),
            functions=("BIAS_IN", "CHANNEL_IO"),
            electrical_types=("power_in", "bidirectional"),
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
        reason=f"Synthetic named power-input project gate selects {mode}.",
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


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_unanchored_named_power_input_open_is_visible_by_default_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        fault=True,
        output_name=f"named-power-input-{gate}-fault",
    )

    findings = _rule_findings(report)
    assert report.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].mode == "review"
    assert findings[0].disposition == "OPEN"
    assert findings[0].evidence["assignments"] == ("J1.1=BIAS_RAIL", "J2.1=<unassigned>")
    assert findings[0].evidence["common_anchor_pin_numbers"] == ()
    assert "do not establish that the contact must connect" in findings[0].message


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_common_power_input_control_is_quiet(synthetic_project: Path, gate: ProjectGate) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        fault=False,
        output_name=f"named-power-input-{gate}-control",
    )

    assert _rule_findings(report) == ()
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"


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
def test_named_power_input_peer_policy_is_respected_at_both_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: str,
    mode: RuleMode | None,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "exact-ignore":
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            fault=True,
            output_name="named-power-input-ignore-baseline",
        )
        baseline_findings = _rule_findings(baseline)
        assert len(baseline_findings) == 1
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=baseline_findings[0].fingerprint,
                reason="Synthetic project reviewed this exact connector power-input exception.",
            ),
        )

    _set_rule_policy(synthetic_project, mode=mode, ignores=ignores)
    report = _run_gate(
        synthetic_project,
        gate=gate,
        fault=True,
        output_name=f"named-power-input-policy-{decision}-{gate}",
    )
    findings = _rule_findings(report)

    assert len(findings) == 1
    assert findings[0].mode == (mode or "review")
    assert findings[0].disposition == disposition
