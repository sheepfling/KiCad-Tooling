"""Carry the generic all-open peer-pin review through project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintReport
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connector_peer_pin_all_open import (
    generic_open_part_id_peer_netlist,
)
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_connector_peer_lint_project,
    run_connector_peer_lint_gate,
    set_connector_peer_rule_policy,
)

RULE_ID = "connector.generic_peer_pin_all_open"
PolicyDecision = Literal["default_off", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_connector_peer_lint_project(tmp_path / "repository")


def _netlist(*, common_assignment: bool) -> bytes:
    observed = generic_open_part_id_peer_netlist()
    if common_assignment:
        nets = dict(observed.nets)
        nets["GND"] = tuple(f"J{index}.2" for index in range(1, 5))
        observed = observed.model_copy(update={"nets": nets})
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
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.evidence["peer_identity"] == ("SYNTHETIC-PASSIVE-PORT-001",)
    assert all(finding.evidence[f"J{index}.2"] == () for index in range(1, 5))
    assert finding.evidence["shared_anchor_contacts"] == ("J1.1 / J2.1 / J3.1 / J4.1 -> +5V",)
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_catalog_default_keeps_generic_all_open_peer_opt_in(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _report(
        synthetic_project,
        gate=gate,
        common_assignment=False,
        output_name=f"generic-peer-all-open-default-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == "off"
    assert finding.disposition == "RULE_OFF"


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_review_exposes_anchored_generic_all_open_peer(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic project opts into generic connector peer review.",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        common_assignment=False,
        output_name=f"generic-peer-all-open-review-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_common_target_assignment_is_a_valid_project_gate_control(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic project opts into generic connector peer review.",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        common_assignment=True,
        output_name=f"generic-peer-all-open-control-{gate}",
    )

    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "UNDECLARED"
    assert tuple(item for item in report.findings if item.rule_id == RULE_ID) == ()


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("default_off", None, "RULE_OFF", id="catalog-default-off"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_generic_all_open_peer_review(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode | None,
    disposition: Literal["RULE_OFF", "OPEN", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        set_connector_peer_rule_policy(
            synthetic_project,
            rule_id=RULE_ID,
            mode="review",
            reason="Synthetic project opts into generic connector peer review.",
        )
        baseline = _report(
            synthetic_project,
            gate="verify",
            common_assignment=False,
            output_name="generic-peer-all-open-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact open generic peer contact.",
            ),
        )

    set_connector_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project gate policy selects {decision}.",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        common_assignment=False,
        output_name=f"generic-peer-all-open-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == (mode or "off")
    assert finding.disposition == disposition
