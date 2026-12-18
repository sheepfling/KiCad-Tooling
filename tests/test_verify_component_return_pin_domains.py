"""Carry split component-return review through source-bound project gates."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.component_return_domains import component_return_pin_domains
from tests.verify_component_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_component_peer_lint_project,
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)

RULE_ID = "component.repeated_return_pin_function"
CONTRACT_RELATIVE_PATH = "examples/projects/controller/tests/contract.json"
PolicyDecision = Literal["review", "block", "off", "ignore"]

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.fixture
def synthetic_project(tmp_path: Path) -> Path:
    return create_component_peer_lint_project(tmp_path / "repository")


def _report(
    project: Path,
    *,
    gate: ProjectGate,
    observed: NetlistContract,
    output_name: str,
) -> DesignLintReport:
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=output_name,
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    contract_path = project / CONTRACT_RELATIVE_PATH
    assert report.policy_path == CONTRACT_RELATIVE_PATH
    assert report.policy_sha256 == hashlib.sha256(contract_path.read_bytes()).hexdigest()
    assert (
        report.netlist_sha256
        == hashlib.sha256(
            peer_pin_netlist_xml(observed, preserve_contract_metadata=True).encode("utf-8")
        ).hexdigest()
    )
    return report


def _findings(report: DesignLintReport):
    return tuple(item for item in report.findings if item.rule_id == RULE_ID)


def _finding(report: DesignLintReport):
    findings = _findings(report)
    assert len(findings) == 1
    finding = findings[0]
    assert finding.subject == "U1 (Lint:MultiReturnComponent): return pins use distinct nets"
    assert finding.evidence == {
        "U1.1": ("RETURN_A",),
        "U1.2": ("RETURN_B",),
        "component_symbol": ("Lint:MultiReturnComponent",),
        "pin_functions": ("U1.1=GND", "U1.2=AGND"),
    }
    return finding


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_gate_reviews_split_component_return_pins(
    synthetic_project: Path,
    gate: ProjectGate,
) -> None:
    report = _report(
        synthetic_project,
        gate=gate,
        observed=component_return_pin_domains(),
        output_name=f"component-return-split-review-{gate}",
    )

    finding = _finding(report)
    assert (finding.mode, finding.disposition) == ("review", "OPEN")


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_open_return_does_not_hide_other_split_at_project_gate(synthetic_project, gate):
    original = component_return_pin_domains()
    observed = original.model_copy(
        update={
            "component_pin_numbers": {"U1": ("1", "2", "3")},
            "pin_functions": {**original.pin_functions, "U1.3": "VSS"},
            "unconnected_nets": {"open": ("U1.3",)},
        }
    )
    report = _report(synthetic_project, gate=gate, observed=observed, output_name=f"partial-{gate}")
    finding = _finding(report)
    assert "U1.3" not in finding.evidence


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "observed",
    (
        pytest.param(component_return_pin_domains(split=False), id="common-return"),
        pytest.param(component_return_pin_domains(dnp=True), id="dnp-component"),
    ),
)
def test_common_and_dnp_returns_are_quiet_gate_controls(
    synthetic_project: Path,
    gate: ProjectGate,
    observed: NetlistContract,
) -> None:
    report = _report(
        synthetic_project,
        gate=gate,
        observed=observed,
        output_name=f"component-return-control-{gate}",
    )

    assert _findings(report) == ()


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
def test_project_policy_controls_split_component_return_review(
    synthetic_project: Path,
    gate: ProjectGate,
    decision: PolicyDecision,
    mode: RuleMode | None,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _report(
            synthetic_project,
            gate="verify",
            observed=component_return_pin_domains(),
            output_name=f"component-return-ignore-baseline-{gate}",
        )
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_finding(baseline).fingerprint,
                reason="Synthetic project reviewed this exact intentional return-domain split.",
            ),
        )

    set_component_peer_rule_policy(
        synthetic_project,
        rule_id=RULE_ID,
        mode=mode,
        ignores=ignores,
        reason=f"Synthetic project selects {decision} for split component returns.",
    )
    report = _report(
        synthetic_project,
        gate=gate,
        observed=component_return_pin_domains(),
        output_name=f"component-return-policy-{decision}-{gate}",
    )

    finding = _finding(report)
    assert finding.mode == ("review" if mode is None else mode)
    assert finding.disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"
