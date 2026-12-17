"""Carry repeated supply-pin review through source-bound project gates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintReport,
    NetlistContract,
)
from tests.design_lint_fixtures import repeated_component_supply_pins
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "component.repeated_supply_pin_function"
PolicyDecision = Literal["review", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_peer_lint_project(tmp_path / "repository")


def _set_rule_policy(
    project: Path,
    *,
    mode: RuleMode | None,
    ignores: tuple[DesignLintIgnore, ...] = (),
    reason: str,
) -> None:
    set_component_peer_rule_policy(
        project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=reason,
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


def _finding(report: DesignLintReport):
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == "U1 (Synthetic:MultiSupplyLogic): VDD supply pins"
    assert finding.evidence == {"U1.1": ("+3V3",), "U1.2": ("+1V8",)}
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_gate_reviews_split_same_function_supply_pins(
    synthetic_project: Path, gate: ProjectGate
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=repeated_component_supply_pins(),
        output_name=f"repeated-supply-pin-review-{gate}",
    )

    finding = _finding(report)
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(repeated_component_supply_pins(split=False), id="shared-rail"),
        pytest.param(
            repeated_component_supply_pins(second_function="VDDIO"),
            id="different-supply-functions",
        ),
        pytest.param(repeated_component_supply_pins(dnp=True), id="dnp-component"),
        pytest.param(
            repeated_component_supply_pins(second_pin_assigned=False), id="open-pin-specific-rule"
        ),
    ),
)
def test_valid_or_more_specific_supply_pin_cases_are_quiet(
    synthetic_project: Path, gate: ProjectGate, observed: NetlistContract
) -> None:
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"repeated-supply-pin-control-{gate}",
    )

    assert not any(item.rule_id == RULE_ID for item in report.findings)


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
def test_project_policy_controls_repeated_supply_pin_review(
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
            observed=repeated_component_supply_pins(),
            output_name="repeated-supply-pin-ignore-baseline",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact split supply-pin exception.",
            ),
        )

    _set_rule_policy(
        synthetic_project,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project gate policy selects {decision}.",
    )
    report = _run_gate(
        synthetic_project,
        gate=gate,
        observed=repeated_component_supply_pins(),
        output_name=f"repeated-supply-pin-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == mode
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"


def test_supply_net_assignments_match_pin_references_case_insensitively(
    synthetic_project: Path,
) -> None:
    source = repeated_component_supply_pins().model_copy(
        update={"nets": {"+3V3": ("u1.1",), "+1V8": ("u1.2",)}}
    )
    report = _run_gate(
        synthetic_project, gate="verify", observed=source, output_name="mixed-case-pins"
    )
    assert _finding(report).evidence == {"U1.1": ("+3V3",), "U1.2": ("+1V8",)}
