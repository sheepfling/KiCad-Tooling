"""Mapped signal endpoint review through project verification gates."""

import xml.etree.ElementTree as ET

import pytest

from tests.test_verify_connector_board_side import _enable_rule, _gate_report, _set_policy
from tests.verify_connector_return_distribution_support import create_project

RULE_ID = "connector.signal_board_side_endpoint_missing"
pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("missing", (False, True), ids=("connected", "missing"))
def test_signal_endpoint_reaches_project_gates(tmp_path, gate: str, missing: bool) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=False)
    _enable_rule(root, RULE_ID)
    if missing:
        _remove_signal_peer(root)

    report = _gate_report(root, gate, f"signal-board-side-{missing}")
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)
    assert len(findings) == int(missing)
    if missing:
        assert findings[0].mode == "review"
        assert findings[0].evidence["contact"] == ("J1.1",)
        assert findings[0].evidence["native_peers"] == ()


def _remove_signal_peer(root) -> None:
    path = root / "build/connector-return-distribution.xml"
    tree = ET.parse(path)
    net = next(item for item in tree.findall(".//nets/net") if item.get("name") == "USB1_DP")
    peer = next(node for node in net.findall("node") if node.get("ref") == "U1")
    net.remove(peer)
    tree.write(path, encoding="utf-8", xml_declaration=True)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("mode", ("block", "off", "ignore"))
def test_signal_endpoint_project_policy(tmp_path, gate: str, mode: str) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=None, split_return=False)
    _remove_signal_peer(root)
    if mode == "ignore":
        _enable_rule(root, RULE_ID)
        initial = _gate_report(root, gate, "signal-initial")
        finding = next(item for item in initial.findings if item.rule_id == RULE_ID)
        _set_policy(root, rule_id=RULE_ID, fingerprint=finding.fingerprint)
    else:
        _set_policy(root, rule_id=RULE_ID, mode=mode)
    report = _gate_report(root, gate, f"signal-{mode}")
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    if mode == "block":
        assert report.status == "FAIL"
        assert finding.mode == "block" and finding.disposition == "OPEN"
    elif mode == "off":
        assert finding.disposition == "RULE_OFF"
    else:
        assert finding.disposition == "IGNORED"
