"""Keep USB peer analysis split by endpoint, path, map, and scan concern."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import (
    FACADE_MAX_LINES,
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    line_count,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
    pytest.mark.evidence_lint,
]

USB_PEER_ANALYSIS_MODULES = (
    "usb_peer_reference_types.py",
    "usb_peer_reference_models.py",
    "usb_peer_endpoint_analysis.py",
    "usb_peer_data_crossing.py",
    "design_lint_usb_peer_data_crossing_candidate_evidence.py",
    "usb_peer_path_analysis.py",
    "usb_peer_inline_path_analysis.py",
    "usb_peer_mapped_protection_evidence.py",
    "usb_peer_protection_shunt_analysis.py",
    "usb_peer_reference_contract.py",
    "usb_peer_reference_decision.py",
    "usb_peer_reference_candidate_models.py",
    "usb_peer_reference_evidence.py",
    "usb_peer_reference_scan.py",
    "usb_peer_unsupported_topology.py",
    "usb_peer_map_identity.py",
    "usb_peer_generic_connector_models.py",
    "usb_peer_generic_connector_candidates.py",
    "design_lint_usb_generic_connector_candidate_evidence.py",
    "design_lint_usb_generic_connector_candidates.py",
    "design_lint_usb_peer_candidate_report.py",
)


def test_usb_peer_reference_review_stays_split_by_responsibility() -> None:
    facade = HWREPO / "usb_peer_reference_review.py"
    modules = [HWREPO / name for name in USB_PEER_ANALYSIS_MODULES]

    assert line_count(facade) < FACADE_MAX_LINES
    assert all(path.is_file() for path in modules)
    module_sizes = {path.name: line_count(path) for path in modules}
    oversized = {
        name: lines for name, lines in module_sizes.items() if lines >= IMPLEMENTATION_MAX_LINES
    }

    assert not oversized, (
        "Keep USB endpoint, path, map, and scan logic in reviewable modules below 500 lines; "
        f"oversized modules: {oversized}"
    )


def test_usb_peer_reference_rule_refs_point_to_the_owning_modules() -> None:
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.usb_peer_reference_review"
    )
    references = {
        item.split("#", maxsplit=1)[0].rsplit("/", maxsplit=1)[-1]
        for item in rule.implementation_refs
    }

    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/usb_peer_reference_decision.py#usb_peer_reference_disposition"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/usb_peer_inline_path_analysis.py#mapped_inline_usb_data_link"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/usb_peer_protection_shunt_analysis.py#mapped_protection_shunt_usb_data_link"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/bus_signal_pairs.py#usb_superspeed_function_identity"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/usb_peer_endpoint_analysis.py#usb_superspeed_endpoints"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/usb_peer_reference_evidence.py"
        "#usb_reference_net_component_observations"
    ) in rule.implementation_refs
    assert (
        "kicad_tooling/hwrepo/usb_peer_path_analysis.py#usb_superspeed_direct_data_link"
        in rule.implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/usb_peer_unsupported_topology.py#unsupported_usb_multi_pin_path_candidates"
        in rule.implementation_refs
    )
    assert references <= {
        *USB_PEER_ANALYSIS_MODULES,
        "bus_signal_pairs.py",
        "peer_reference_assignments.py",
        "design_lint_candidate_aggregation.py",
        "design_lint_peer_candidates.py",
        "design_lint_usb_generic_connector_candidate_evidence.py",
        "design_lint_usb_generic_connector_candidates.py",
    }


def test_usb_peer_crossing_rule_routes_through_its_typed_source_owner() -> None:
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.usb_peer_data_pair_crossed"
    )
    evidence_owner = "kicad_tooling/hwrepo/design_lint_usb_peer_data_crossing_candidate_evidence.py"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/usb_peer_data_crossing.py#usb_peer_data_pair_crossing_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert f"{evidence_owner}#UsbPeerDataCrossingEvidence" in rule.implementation_refs
    assert f"{evidence_owner}#UsbPeerDataCrossingCandidate" in rule.implementation_refs
    assert f"{evidence_owner}#project_usb_peer_data_crossing_evidence" in rule.implementation_refs

    owner = HWREPO / "usb_peer_data_crossing.py"
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    predicate = next(
        node
        for node in owner_tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "usb_peer_data_pair_crossing_candidates"
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "UsbPeerDataCrossingCandidate"
        and node.func.attr == "from_source_evidence"
        for node in ast.walk(predicate)
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(predicate)
    )


def test_usb_peer_scan_reuses_one_typed_pin_index_for_reference_evidence() -> None:
    evidence_path = HWREPO / "usb_peer_reference_evidence.py"
    evidence_tree = ast.parse(
        evidence_path.read_text(encoding="utf-8"), filename=evidence_path.name
    )
    evidence_function = next(
        node
        for node in evidence_tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "usb_reference_net_component_observations"
    )
    assignments_parameter = next(
        arg for arg in evidence_function.args.kwonlyargs if arg.arg == "assignments"
    )
    assert assignments_parameter.annotation is not None
    assert any(
        isinstance(node, ast.Name) and node.id == "UsbPeerPinNetIndex"
        for node in ast.walk(assignments_parameter.annotation)
    )
    assert any(
        isinstance(node, ast.Attribute)
        and node.attr == "nets_by_pin_key"
        and isinstance(node.value, ast.Name)
        and node.value.id == "assignments"
        for node in ast.walk(evidence_function)
    )
    assert not any(
        isinstance(node, ast.Name) and node.id == "pin_net_assignments"
        for node in ast.walk(evidence_function)
    )

    scan_path = HWREPO / "usb_peer_reference_scan.py"
    scan_tree = ast.parse(scan_path.read_text(encoding="utf-8"), filename=scan_path.name)
    evidence_call = next(
        node
        for node in ast.walk(scan_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "usb_reference_net_component_observations"
    )
    assert any(
        keyword.arg == "assignments"
        and isinstance(keyword.value, ast.Name)
        and keyword.value.id == "assignments"
        for keyword in evidence_call.keywords
    )

    endpoint_path = HWREPO / "usb_peer_endpoint_analysis.py"
    endpoint_tree = ast.parse(
        endpoint_path.read_text(encoding="utf-8"), filename=endpoint_path.name
    )
    reference_pin_function = next(
        node
        for node in endpoint_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "usb_endpoint_reference_pins"
    )
    assert any(arg.arg == "assignments" for arg in reference_pin_function.args.args)
    index_call_nodes = [
        node
        for node in ast.walk(reference_pin_function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "pin_net_index"
    ]
    fallback = next(
        node
        for node in ast.walk(reference_pin_function)
        if isinstance(node, ast.If)
        and isinstance(node.test, ast.Compare)
        and isinstance(node.test.left, ast.Name)
        and node.test.left.id == "assignments"
        and any(
            isinstance(value, ast.Constant) and value.value is None
            for value in node.test.comparators
        )
    )
    assert len(index_call_nodes) == 1
    assert index_call_nodes[0] in tuple(ast.walk(fallback))
    for owner_name in ("usb_endpoint", "usb_superspeed_endpoints"):
        owner = next(
            node
            for node in endpoint_tree.body
            if isinstance(node, ast.FunctionDef) and node.name == owner_name
        )
        assert any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "usb_endpoint_reference_pins"
            and any(
                keyword.arg == "assignments"
                and isinstance(keyword.value, ast.Name)
                and keyword.value.id == "assignments"
                for keyword in node.keywords
            )
            for node in ast.walk(owner)
        )
