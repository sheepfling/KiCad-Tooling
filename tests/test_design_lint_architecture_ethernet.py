"""Keep Ethernet protocol predicates in focused theme-owned modules."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.bus_ethernet_pair_labels import (
    ethernet_data_label_mismatch_candidates,
    ethernet_management_label_mismatch_candidates,
)
from kicad_tooling.hwrepo.design_lint_bus_ethernet_label_candidate_evidence import (
    EthernetLabelMismatchCandidate,
    project_ethernet_label_mismatch_evidence,
)
from kicad_tooling.hwrepo.design_lint_ethernet_management_same_net_candidate_evidence import (
    EthernetManagementSameNetCandidate,
    EthernetManagementSameNetEvidence,
    project_ethernet_management_same_net_evidence,
)
from tests.design_lint_fixtures.ethernet_data_labels import ethernet_data_label_netlist
from tests.design_lint_fixtures.ethernet_management_labels import ethernet_management_netlist
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
    pytest.mark.evidence_lint,
]


def test_ethernet_data_label_rule_uses_a_focused_predicate_owner() -> None:
    from kicad_tooling.hwrepo.design_lint import rule_catalog

    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.ethernet_data_label_mismatch"
    )
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/bus_ethernet_pair_labels.py#ethernet_data_label_mismatch_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/bus_signal_pairs.py#ethernet_data_pair_function_role"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/design_lint_bus_ethernet_label_candidate_evidence.py#"
        "project_ethernet_label_mismatch_evidence"
    ) in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/design_lint_bus_ethernet_label_candidate_evidence.py#"
        "ethernet_data_net_label_role"
    ) in rule.implementation_refs


def test_ethernet_management_label_rule_uses_a_focused_predicate_owner() -> None:
    from kicad_tooling.hwrepo.design_lint import rule_catalog

    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "bus.ethernet_management_label_mismatch"
    )
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/bus_ethernet_pair_labels.py#"
        "ethernet_management_label_mismatch_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/design_lint_bus_ethernet_label_candidate_evidence.py#"
        "project_ethernet_label_mismatch_evidence"
    ) in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/design_lint_bus_ethernet_label_candidate_evidence.py#"
        "ethernet_management_net_label_role"
    ) in rule.implementation_refs


def test_ethernet_management_unconnected_rule_has_a_bounded_theme_owner() -> None:
    from kicad_tooling.hwrepo.design_lint import rule_catalog

    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "bus.ethernet_management_unconnected_pin"
    )
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/bus_ethernet_unconnected_management.py#"
        "ethernet_management_unconnected_pin_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/bus_signal_pairs.py#ethernet_management_function_role"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/casefold_mapping_lookup.py#lookup_unique_casefold"
        in rule.implementation_refs
    )
    assert line_count(HWREPO / "bus_ethernet_unconnected_management.py") < IMPLEMENTATION_MAX_LINES


def test_ethernet_management_same_net_rule_has_a_focused_theme_owner() -> None:
    from kicad_tooling.hwrepo.design_lint import rule_catalog

    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.ethernet_management_same_net"
    )
    owner = (
        "kicad_tooling/hwrepo/ethernet_management_same_net.py#"
        "ethernet_management_same_net_candidates"
    )
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == owner
    assert owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/bus_signal_pairs.py#ethernet_management_function_role"
        in rule.implementation_refs
    )
    source = (HWREPO / "ethernet_management_same_net.py").read_text(encoding="utf-8")
    module = ast.parse(source, filename="ethernet_management_same_net.py")
    assert any(
        isinstance(node, ast.FunctionDef) and node.name == "ethernet_management_same_net_candidates"
        for node in module.body
    )
    assert line_count(HWREPO / "ethernet_management_same_net.py") < IMPLEMENTATION_MAX_LINES


@pytest.mark.design_lint_rule(rule_id="bus.ethernet_management_same_net")
def test_ethernet_management_same_net_rule_retains_typed_source_evidence() -> None:
    from kicad_tooling.hwrepo.design_lint import rule_catalog
    from kicad_tooling.hwrepo.ethernet_management_same_net import (
        ethernet_management_same_net_candidates,
    )

    path = HWREPO / "design_lint_ethernet_management_same_net_candidate_evidence.py"
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.ethernet_management_same_net"
    )
    evidence_owner = (
        "kicad_tooling/hwrepo/design_lint_ethernet_management_same_net_candidate_evidence.py"
    )
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/ethernet_management_same_net.py#"
        "ethernet_management_same_net_candidates"
    )
    assert f"{evidence_owner}#EthernetManagementSameNetEvidence" in rule.implementation_refs
    assert f"{evidence_owner}#EthernetManagementSameNetCandidate" in rule.implementation_refs
    assert (
        f"{evidence_owner}#project_ethernet_management_same_net_evidence"
        in rule.implementation_refs
    )
    assert line_count(path) < IMPLEMENTATION_MAX_LINES

    source = ethernet_management_netlist(labels=("ETH_MGMT", "ETH_MGMT"))
    candidate = ethernet_management_same_net_candidates(source)[0]
    assert isinstance(candidate, EthernetManagementSameNetCandidate)
    assert isinstance(candidate.source_evidence, EthernetManagementSameNetEvidence)
    assert candidate.source_evidence.observed is source
    assert (
        candidate.evidence
        == project_ethernet_management_same_net_evidence(candidate.source_evidence).evidence
    )

    predicate_path = HWREPO / "ethernet_management_same_net.py"
    predicate_tree = ast.parse(
        predicate_path.read_text(encoding="utf-8"), filename=predicate_path.name
    )
    predicate = next(
        node
        for node in predicate_tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "ethernet_management_same_net_candidates"
    )
    calls = [node for node in ast.walk(predicate) if isinstance(node, ast.Call)]
    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in calls
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(predicate)
    )


def test_ethernet_management_peer_reference_rule_has_a_focused_theme_owner() -> None:
    from kicad_tooling.hwrepo.design_lint import rule_catalog

    rule = next(
        item
        for item in rule_catalog().rules
        if item.rule_id == "bus.ethernet_management_peer_reference_review"
    )
    owner = (
        "kicad_tooling/hwrepo/ethernet_management_peer_reference.py#"
        "ethernet_management_peer_reference_candidates"
    )
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == owner
    assert owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/bus_signal_pairs.py#ethernet_management_function_role"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/peer_reference_assignments.py#peer_reference_assignments"
        in rule.implementation_refs
    )
    scan_ref = (
        "kicad_tooling/hwrepo/ethernet_management_peer_reference_scan.py#"
        "ethernet_management_peer_reference_groups"
    )
    evidence_owner = (
        "kicad_tooling/hwrepo/design_lint_ethernet_management_peer_reference_candidate_evidence.py"
    )
    assert scan_ref in rule.implementation_refs
    for symbol in (
        "EthernetManagementPeerReferenceSourceEvidence",
        "EthernetManagementPeerReferenceCandidate",
        "project_ethernet_management_peer_reference_evidence",
    ):
        assert f"{evidence_owner}#{symbol}" in rule.implementation_refs

    source = (HWREPO / "ethernet_management_peer_reference.py").read_text(encoding="utf-8")
    module = ast.parse(source, filename="ethernet_management_peer_reference.py")
    predicate = next(
        node
        for node in module.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "ethernet_management_peer_reference_candidates"
    )
    assert predicate is not None
    calls = [node for node in ast.walk(predicate) if isinstance(node, ast.Call)]
    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in calls
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(predicate)
    )
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "ethernet_management_peer_reference_candidates"
        for node in module.body
    )
    assert line_count(HWREPO / "ethernet_management_peer_reference.py") < IMPLEMENTATION_MAX_LINES
    assert (
        line_count(HWREPO / "ethernet_management_peer_reference_scan.py") < IMPLEMENTATION_MAX_LINES
    )
    assert (
        line_count(HWREPO / "design_lint_ethernet_management_peer_reference_candidate_evidence.py")
        < IMPLEMENTATION_MAX_LINES
    )


def test_peer_reference_suppression_uses_typed_component_return_evidence() -> None:
    from kicad_tooling.hwrepo.design_lint import rule_catalog

    suppression_path = HWREPO / "peer_reference_candidate_suppression.py"
    suppression_tree = ast.parse(
        suppression_path.read_text(encoding="utf-8"), filename=suppression_path.name
    )
    definitions = {
        node.name: node for node in suppression_tree.body if isinstance(node, ast.FunctionDef)
    }
    assert "component_peer_return_reference_evidence" in definitions
    covers = definitions["component_peer_review_covers_references"]
    assert not any(
        isinstance(node, ast.Attribute) and node.attr == "evidence" for node in ast.walk(covers)
    )
    assert any(
        isinstance(node, ast.Attribute) and node.attr == "divergence" for node in ast.walk(covers)
    )
    assert line_count(suppression_path) < IMPLEMENTATION_MAX_LINES

    refs = {
        "typed": (
            "kicad_tooling/hwrepo/design_lint_component_peer_candidate_evidence.py#"
            "PeerPowerPinDivergenceEvidence"
        ),
        "adapter": (
            "kicad_tooling/hwrepo/peer_reference_candidate_suppression.py#"
            "component_peer_return_reference_evidence"
        ),
        "shared": (
            "kicad_tooling/hwrepo/peer_reference_candidate_suppression.py#"
            "component_peer_review_covers_references"
        ),
    }
    rule_ids = (
        "bus.i2c_peer_reference_review",
        "bus.i3c_peer_reference_review",
        "bus.spi_peer_reference_review",
        "bus.ethernet_management_peer_reference_review",
        "bus.can_peer_reference_review",
        "bus.rs485_peer_reference_review",
    )
    rules = {rule.rule_id: rule for rule in rule_catalog().rules if rule.rule_id in rule_ids}
    assert set(rules) == set(rule_ids)
    for rule_id, rule in rules.items():
        assert refs["typed"] in rule.implementation_refs
        assert refs["adapter"] in rule.implementation_refs
        if rule_id in {
            "bus.i2c_peer_reference_review",
            "bus.i3c_peer_reference_review",
            "bus.ethernet_management_peer_reference_review",
        }:
            assert refs["shared"] in rule.implementation_refs

    for filename, function_name in (
        ("design_lint_can_candidates.py", "can_peer_reference_candidates"),
        ("design_lint_rs485_candidates.py", "rs485_peer_reference_candidates"),
    ):
        path = HWREPO / filename
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=filename)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == function_name
        )
        assert not any(
            isinstance(node, ast.Attribute) and node.attr == "evidence"
            for node in ast.walk(function)
        ), f"{function_name} must consume typed peer return evidence"


def test_ethernet_label_adapters_retain_the_native_source_and_project_typed_evidence() -> None:
    owner_path = HWREPO / "design_lint_bus_ethernet_label_candidate_evidence.py"
    route_path = HWREPO / "bus_ethernet_pair_labels.py"
    route_tree = ast.parse(route_path.read_text(encoding="utf-8"), filename=route_path.name)
    route_functions = {
        node.name: node for node in route_tree.body if isinstance(node, ast.FunctionDef)
    }

    assert line_count(owner_path) < IMPLEMENTATION_MAX_LINES
    for name in (
        "ethernet_data_label_mismatch_candidates",
        "ethernet_management_label_mismatch_candidates",
    ):
        function = route_functions[name]
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "from_source_evidence"
            for node in ast.walk(function)
        ), name
        assert not any(
            isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
        ), name

    data_source = ethernet_data_label_netlist(
        ("TDP", "TDN", "RDP", "RDN"),
        ("ETH_RX_P", "ETH_RX_N", "ETH_TX_P", "ETH_TX_N"),
    )
    management_source = ethernet_management_netlist(labels=("ETH_MDIO", "ETH_MDC"))
    (data_candidate, *_more_data) = ethernet_data_label_mismatch_candidates(data_source)
    (management_candidate, *_more_management) = ethernet_management_label_mismatch_candidates(
        management_source
    )

    for candidate, source in (
        (data_candidate, data_source),
        (management_candidate, management_source),
    ):
        assert isinstance(candidate, EthernetLabelMismatchCandidate)
        assert candidate.source_evidence.observed is source
        assert (
            candidate.evidence
            == project_ethernet_label_mismatch_evidence(candidate.source_evidence).evidence
        )


def test_ethernet_data_unconnected_rule_has_a_bounded_theme_owner() -> None:
    from kicad_tooling.hwrepo.design_lint import rule_catalog

    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.ethernet_data_unconnected_pin"
    )
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/bus_ethernet_unconnected_data.py#"
        "ethernet_data_unconnected_pin_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/design_lint_ethernet_unconnected_candidates.py#"
        "ethernet_unconnected_pin_candidates" in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/bus_signal_pairs.py#ethernet_data_pair_function_role"
        in rule.implementation_refs
    )
    assert line_count(HWREPO / "bus_ethernet_unconnected_data.py") < IMPLEMENTATION_MAX_LINES
    assert (
        line_count(HWREPO / "design_lint_ethernet_unconnected_candidates.py")
        < IMPLEMENTATION_MAX_LINES
    )
