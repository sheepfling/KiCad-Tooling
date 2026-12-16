"""Verify project gates preserve the authored stateful connector contact map."""

import hashlib
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.test_connector_stateful_contacts import _map, _observed
from tests.verify_component_peer_gate_support import (
    run_component_peer_lint_gate,
    set_component_peer_rule_policy,
)
from tests.verify_connector_peer_gate_support import (
    ProjectGate,
    RuleMode,
    create_connector_peer_lint_project,
)

RULE_ID = "connector.stateful_contact_topology_mismatch"

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _project(path: Path) -> Path:
    project = create_connector_peer_lint_project(path)
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": policy.model_copy(update={"connector_stateful_contact_map": _map()})
            }
        ),
    )
    return project


def _report(
    project: Path, gate: ProjectGate, *, shorted: bool = True, dnp: bool = False, name: str
) -> DesignLintReport:
    observed = _observed(tip_pair_same_net=shorted, dnp=dnp)
    report = run_component_peer_lint_gate(
        project,
        rule_id=RULE_ID,
        gate=gate,
        observed=observed,
        output_name=name,
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    assert (
        report.netlist_sha256
        == hashlib.sha256(
            peer_pin_netlist_xml(observed, preserve_contract_metadata=True).encode("utf-8")
        ).hexdigest()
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
def test_shorted_stateful_contacts_reach_project_gates(tmp_path: Path, gate: ProjectGate) -> None:
    project = _project(tmp_path / "repository")
    findings = _findings(_report(project, gate, name=f"stateful-fault-{gate}"))
    assert len(findings) == 1
    finding = findings[0]
    assert (finding.mode, finding.disposition) == ("review", "OPEN")
    assert finding.evidence["first_nets"] == finding.evidence["second_nets"] == ("AUDIO_TIP",)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("dnp", (False, True), ids=("distinct-contacts", "dnp"))
def test_stateful_contact_controls_are_quiet(tmp_path: Path, gate: ProjectGate, dnp: bool) -> None:
    project = _project(tmp_path / "repository")
    assert not _findings(
        _report(project, gate, shorted=dnp, dnp=dnp, name=f"stateful-control-{gate}")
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
def test_stateful_contact_project_policy(
    tmp_path: Path,
    gate: ProjectGate,
    decision: str,
    mode: RuleMode | None,
    disposition: Literal["OPEN", "RULE_OFF", "IGNORED"],
) -> None:
    project = _project(tmp_path / "repository")
    ignores: tuple[DesignLintIgnore, ...] = ()
    if decision == "ignore":
        baseline = _report(project, "verify", name=f"stateful-baseline-{gate}")
        ignores = (
            DesignLintIgnore(
                rule_id=RULE_ID,
                fingerprint=_findings(baseline)[0].fingerprint,
                reason="Synthetic reviewed contact topology.",
            ),
        )
    set_component_peer_rule_policy(
        project, rule_id=RULE_ID, mode=mode, ignores=ignores, reason=f"Synthetic {decision} policy."
    )
    report = _report(project, gate, name=f"stateful-{decision}-{gate}")
    findings = _findings(report)
    assert len(findings) == 1
    assert findings[0].mode == ("review" if mode is None else mode)
    assert findings[0].disposition == disposition
    if decision == "block":
        assert report.status == "FAIL"
