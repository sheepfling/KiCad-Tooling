"""Run connector return-distribution requirements through project gates."""

from __future__ import annotations

import pytest

from tests.verify_connector_return_distribution_support import (
    check_all_project,
    create_project,
    verify_project,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]


def _gate_report(gate: str, root, name: str):
    if gate == "verify":
        report = verify_project(root)
        assert report.design_lint is not None
        return report.design_lint
    summary, report = check_all_project(root, name)
    assert summary.status in {"PASS", "FAIL"}
    return report


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    "split_return", (True, False), ids=("separate-return-net", "shared-return-net")
)
def test_authored_ratio_fault_is_review_in_both_project_gates(
    tmp_path, gate: str, split_return: bool
) -> None:
    root = create_project(
        tmp_path / "repository",
        maximum_ratio=1.0,
        split_return=split_return,
    )

    report = _gate_report(gate, root, f"check-all-{split_return}")

    findings = tuple(
        item for item in report.findings if item.rule_id == "connector.return_distribution"
    )
    assert report.status == "REVIEW"
    assert report.connector_return_distribution.status == "COMPLETE"
    assert {item.subject.split(":", maxsplit=1)[0] for item in findings} == {"J1", "J2", "J3"}
    assert all(item.evidence["signal_contact_count"] == ("2",) for item in findings)
    assert all(item.evidence["return_contact_count"] == ("1",) for item in findings)
    assert all(item.evidence["maximum_signal_to_return_ratio"] == ("1",) for item in findings)
    assert report.connector_return_distribution.netlist_sha256 is not None
    assert report.connector_return_distribution.interface_catalog_sha256 is not None


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_project_can_block_out_of_range_ratio(tmp_path, gate: str) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=1.0, mode="block")

    report = _gate_report(gate, root, "check-all-block")

    findings = tuple(
        item for item in report.findings if item.rule_id == "connector.return_distribution"
    )
    assert report.status == "FAIL"
    assert len(findings) == 3
    assert all(item.mode == "block" for item in findings)


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize(
    ("maximum_ratio", "configured"),
    ((2.0, True), (None, False)),
    ids=("exact-boundary", "no-threshold"),
)
def test_boundary_and_unconfigured_controls_are_quiet(
    tmp_path, gate: str, maximum_ratio: float | None, configured: bool
) -> None:
    root = create_project(
        tmp_path / "repository",
        maximum_ratio=maximum_ratio,
        split_return=False,
    )

    report = _gate_report(gate, root, f"check-all-{configured}")

    assert not any(item.rule_id == "connector.return_distribution" for item in report.findings)
    expected_coverage = "COMPLETE" if configured else "NOT_REQUESTED"
    assert report.connector_return_distribution.status == expected_coverage


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("open_return", (False, True), ids=("connected", "open"))
def test_connected_return_minimum_reaches_project_gates(tmp_path, gate, open_return):
    root = create_project(
        tmp_path / "repository",
        maximum_ratio=2.0,
        split_return=False,
        minimum_connected_return_pins=1,
        open_return=open_return,
    )
    report = _gate_report(gate, root, f"connected-{gate}-{open_return}")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert len(findings) == int(open_return)
    if open_return:
        assert findings[0].subject.startswith("J3:")
        assert findings[0].evidence["connected_return_pins"] == ()


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("allowed", ("BOARD_GND", "OTHER_RETURN"))
def test_allowed_return_net_reaches_project_gates(tmp_path, gate, allowed):
    root = create_project(
        tmp_path / "repository",
        maximum_ratio=2.0,
        split_return=False,
        minimum_connected_return_pins=1,
        allowed_return_nets=(allowed,),
    )
    report = _gate_report(gate, root, f"allowed-{gate}-{allowed}")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert len(findings) == (0 if allowed == "BOARD_GND" else 3)
    if findings:
        assert findings[0].evidence["allowed_return_nets"] == (allowed,)
        assert findings[0].evidence["matching_return_pins"] == ()


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("split", (False, True), ids=("shared", "split"))
def test_common_return_requirement_reaches_project_gates(tmp_path, gate, split):
    root = create_project(
        tmp_path / "repository",
        maximum_ratio=2.0,
        split_return=split,
        minimum_connected_return_pins=1,
        require_common_return_net=True,
    )
    report = _gate_report(gate, root, f"common-{gate}-{split}")
    # Each fixture connector has one return, so each meets the common-net minimum.
    assert not any(f.rule_id == "connector.return_distribution" for f in report.findings)
    assert all(e.require_common_return_net for e in report.connector_return_distribution.entries)
    assert all(
        len(e.return_net_memberships) == 1 for e in report.connector_return_distribution.entries
    )


@pytest.mark.design_lint_rule(rule_id="connector.return_distribution")
@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("split", (False, True), ids=("shared", "split"))
def test_shared_return_across_connectors_reaches_project_gates(tmp_path, gate, split):
    root = create_project(
        tmp_path / "repository",
        maximum_ratio=2.0,
        split_return=split,
        minimum_connected_return_pins=1,
        require_common_return_net=True,
        require_shared_return_net=True,
    )
    report = _gate_report(gate, root, f"shared-{gate}-{split}")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert len(findings) == (3 if split else 0)
    for finding in findings:
        assert finding.evidence["return_peer_connectors"] == ("J1", "J2", "J3")
        assert finding.evidence["shared_return_nets"] == ()
    if not split:
        assert all(
            entry.shared_return_nets == ("BOARD_GND",)
            for entry in report.connector_return_distribution.entries
        )
