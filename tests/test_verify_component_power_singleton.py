"""Power-input singleton review through project verification gates."""

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintRuleOverride,
    ProjectTestContract,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.power_singleton import power_singleton_netlist
from tests.verify_connector_return_distribution_support import (
    check_all_project,
    create_project,
    verify_project,
)

RULE_ID = "component.power_input_without_physical_peer"
pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _project(tmp_path, *, connected=False):
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=False)
    observed = power_singleton_netlist(("R1.1",) if connected else ())
    (root / "build/connector-return-distribution.xml").write_text(
        peer_pin_netlist_xml(observed), encoding="utf-8"
    )
    return root


def _report(root, gate, name):
    if gate == "verify":
        result = verify_project(root)
        assert result.design_lint is not None
        return result.design_lint
    summary, report = check_all_project(root, name)
    assert summary.status in {"PASS", "FAIL"}
    return report


def _policy(root, *, mode=None, fingerprint=None):
    path = root / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    policy = contract.design_lint
    assert policy is not None
    if mode is not None:
        rule = DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason="Synthetic gate policy")
        policy = policy.model_copy(update={"rules": (*policy.rules, rule)})
    if fingerprint is not None:
        ignore = DesignLintIgnore(
            rule_id=RULE_ID, fingerprint=fingerprint, reason="Synthetic review"
        )
        policy = policy.model_copy(update={"ignores": (*policy.ignores, ignore)})
    write_model(path, contract.model_copy(update={"design_lint": policy}))


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("connected", (False, True))
def test_singleton_fault_and_control_reach_project_gates(tmp_path, gate, connected):
    report = _report(_project(tmp_path, connected=connected), gate, "singleton")
    findings = tuple(f for f in report.findings if f.rule_id == RULE_ID)
    assert len(findings) == int(not connected)
    if findings:
        assert findings[0].mode == "review"
        assert findings[0].evidence["pin"] == ("U1.1",)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("mode", ("block", "off"))
def test_singleton_policy_reaches_project_gates(tmp_path, gate, mode):
    root = _project(tmp_path)
    _policy(root, mode=mode)
    report = _report(root, gate, mode)
    findings = tuple(f for f in report.findings if f.rule_id == RULE_ID)
    if mode == "block":
        assert report.status == "FAIL"
        assert findings[0].mode == "block"
    else:
        assert not any(f.disposition == "OPEN" for f in findings)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_singleton_exact_ignore_reaches_project_gates(tmp_path, gate):
    root = _project(tmp_path)
    initial = _report(root, gate, "initial")
    finding = next(f for f in initial.findings if f.rule_id == RULE_ID)
    _policy(root, fingerprint=finding.fingerprint)
    report = _report(root, gate, "ignored")
    ignored = next(f for f in report.findings if f.rule_id == RULE_ID)
    assert ignored.disposition == "IGNORED"
