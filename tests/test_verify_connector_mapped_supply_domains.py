"""Carry mapped connector supply-domain review through project gates."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.verify_component_peer_gate_support import run_component_peer_lint_gate
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    set_connector_peer_rule_policy,
)
from tests.verify_connector_supply_domain_gate_support import (
    create_supply_domain_project,
    supply_domain_netlist,
)

RULE_ID = "connector.mapped_supply_domains_share_net"
pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _report(
    project: Path, gate: ProjectGate, *, common: bool = True, name: str
) -> DesignLintReport:
    observed = supply_domain_netlist(common=common)
    netlist = peer_pin_netlist_xml(observed).encode("utf-8")
    # The shared connector gate helper expects undeclared coverage; mapped coverage
    # is checked through the general source-bound adapter instead.
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=name,
        require_peer_pin_coverage=False,
    )
    assert report.netlist_sha256 == hashlib.sha256(netlist).hexdigest()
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
def test_shared_distinct_supply_domains_reach_project_gates(
    tmp_path: Path, gate: ProjectGate
) -> None:
    project = create_supply_domain_project(tmp_path / "repository")
    report = _report(project, gate, name=f"mapped-supply-fault-{gate}")
    findings = _findings(report)
    assert len(findings) == 1
    finding = findings[0]
    assert (finding.mode, finding.disposition) == ("review", "OPEN")
    assert finding.evidence["native_shared_net"] == ("SHARED_SUPPLY",)
    assert finding.evidence["reviewed_voltage_domains"] == ("external-5v", "serial-vbus")
    assert finding.evidence["J1.2"] == finding.evidence["J2.5"] == ("SHARED_SUPPLY",)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("same_domain", (True, False), ids=("same-domain", "separate-nets"))
def test_valid_supply_domain_controls_are_quiet(
    tmp_path: Path, gate: ProjectGate, same_domain: bool
) -> None:
    project = create_supply_domain_project(tmp_path / "repository", same_domain=same_domain)
    report = _report(project, gate, common=same_domain, name=f"mapped-supply-control-{gate}")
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
def test_project_policy_controls_mapped_supply_domain_review(
    tmp_path: Path,
    gate: ProjectGate,
    decision: str,
    mode: RuleMode | None,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    project = create_supply_domain_project(tmp_path / "repository")
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _report(project, "verify", name=f"mapped-supply-baseline-{gate}")
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_findings(baseline)[0].fingerprint,
                reason="Synthetic reviewed shared supply node.",
            ),
        )
    set_connector_peer_rule_policy(
        project, rule_id=RULE_ID, mode=mode, ignores=ignores, reason=f"Synthetic {decision} policy."
    )
    report = _report(project, gate, name=f"mapped-supply-{decision}-{gate}")
    findings = _findings(report)
    assert len(findings) == 1
    assert findings[0].mode == ("review" if mode is None else mode)
    assert findings[0].disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"
