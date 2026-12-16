"""Carry the fitted-capacitor review through source-bound project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.models import (
    DesignLintFinding,
    DesignLintIgnore,
    DesignLintReport,
    NetlistContract,
)
from tests.design_lint_fixtures import ic_power_decoupling_fixture
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "power.ic_rail_without_fitted_capacitor"
PolicyDecision = Literal["review", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.rule_gate_integrity,
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_peer_lint_project(tmp_path / "repository")


def _set_rule_policy(
    project: Path,
    *,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
) -> None:
    set_component_peer_rule_policy(
        project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason="Synthetic project records an IC rail capacitor review decision.",
    )


def _run_gate(
    project: Path,
    *,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    return run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=output_name,
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )


def _finding(report: DesignLintReport) -> DesignLintFinding:
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == "+3V3: IC supply decoupling review"
    assert finding.evidence == {
        "net": ("+3V3",),
        "power_input_pins": ("U1.1",),
        "component_references": ("U1",),
    }
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_gate_reviews_ic_rail_without_fitted_capacitor(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=ic_power_decoupling_fixture(),
        output_name=f"ic-rail-no-cap-review-{gate}",
    )

    finding = _finding(report)
    assert report.status == "REVIEW"
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("observed", "expected"),
    (
        pytest.param(ic_power_decoupling_fixture(capacitor_net="+3V3"), False, id="fitted-cap"),
        pytest.param(
            ic_power_decoupling_fixture(capacitor_net="+3V3", dnp_capacitor=True),
            True,
            id="dnp-cap-does-not-count",
        ),
        pytest.param(ic_power_decoupling_fixture(dnp_ic=True), False, id="dnp-ic-excluded"),
        pytest.param(
            ic_power_decoupling_fixture(capacitor_net="+3V3", capacitor_reference_net="CAP_REF"),
            True,
            id="unrecognized-return-does-not-count",
        ),
    ),
)
def test_fitted_population_and_return_controls_reach_project_gates(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
    expected: bool,
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"ic-rail-no-cap-control-{gate}-{expected}",
    )

    present = any(item.rule_id == RULE_ID for item in report.findings)
    assert present is expected


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("decision", "mode", "disposition"),
    (
        pytest.param("review", "review", "OPEN", id="project-review"),
        pytest.param("block", "block", "OPEN", id="project-block"),
        pytest.param("off", "off", "RULE_OFF", id="project-off"),
        pytest.param("ignore", "review", "IGNORED", id="exact-ignore"),
    ),
)
def test_project_policy_controls_ic_rail_capacitor_review(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _run_gate(
            synthetic_project,
            gate="verify",
            observed=ic_power_decoupling_fixture(),
            output_name="ic-rail-no-cap-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact remote decoupling exception.",
            ),
        )

    _set_rule_policy(synthetic_project, mode=mode, ignores=ignores)
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=ic_power_decoupling_fixture(),
        output_name=f"ic-rail-no-cap-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == mode
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"
