"""Exercise connector board-side endpoint review through project gates."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintRuleOverride,
    ProjectTestContract,
)
from tests.verify_connector_return_distribution_support import (
    check_all_project,
    create_project,
    verify_project,
)

RULE_ID = "connector.board_side_endpoint_missing"

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("split", (False, True), ids=("shared", "split"))
def test_board_side_review_reaches_project_gates(tmp_path, gate: str, split: bool) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=split)
    # The fixture helper owns the synthetic XML. Its split case has J3.4 alone.
    _enable_rule(root)
    report = _gate_report(root, gate, f"board-side-{split}")

    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == int(split)
    if split:
        assert findings[0].mode == "review"
        assert findings[0].evidence["contact"] == ("J3.4",)
        assert findings[0].evidence["net"] == ("USB3_GND",)
    assert report.connector_coverage.status == "COMPLETE"


def _gate_report(root, gate: str, name: str):
    if gate == "verify":
        verified = verify_project(root)
        assert verified.design_lint is not None
        return verified.design_lint
    summary, report = check_all_project(root, name)
    assert summary.status in {"PASS", "FAIL"}
    return report


def _enable_rule(root, rule_id=RULE_ID):
    path = root / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    policy = contract.design_lint
    assert policy is not None
    policy = policy.model_copy(
        update={"rules": tuple(r for r in policy.rules if r.rule_id != rule_id)}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))


def _set_policy(root, *, rule_id=RULE_ID, mode=None, fingerprint=None):
    _enable_rule(root, rule_id)
    path = root / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    policy = contract.design_lint
    assert policy is not None
    if mode is not None:
        override = DesignLintRuleOverride(
            rule_id=rule_id, mode=mode, reason="Synthetic gate policy"
        )
        policy = policy.model_copy(update={"rules": (*policy.rules, override)})
    if fingerprint is not None:
        ignore = DesignLintIgnore(
            rule_id=rule_id, fingerprint=fingerprint, reason="Synthetic review"
        )
        policy = policy.model_copy(update={"ignores": (*policy.ignores, ignore)})
    write_model(path, contract.model_copy(update={"design_lint": policy}))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("mode", ("block", "off"))
def test_project_policy_controls_board_side_review(tmp_path, gate, mode):
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=True)
    _set_policy(root, mode=mode)
    report = _gate_report(root, gate, f"board-side-{mode}")
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    if mode == "block":
        assert report.status == "FAIL"
        assert findings[0].mode == "block"
    else:
        assert not any(item.disposition == "OPEN" for item in findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_exact_fingerprint_ignore_reaches_project_gates(tmp_path, gate):
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=True)
    _enable_rule(root)
    initial = _gate_report(root, gate, "initial")
    finding = next(item for item in initial.findings if item.rule_id == RULE_ID)
    _set_policy(root, fingerprint=finding.fingerprint)
    report = _gate_report(root, gate, "ignored")
    ignored = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert ignored.fingerprint == finding.fingerprint
    assert ignored.disposition == "IGNORED"
