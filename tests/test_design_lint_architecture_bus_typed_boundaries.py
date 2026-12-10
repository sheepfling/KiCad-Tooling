"""Guard small bus and peer-candidate dispatch coordinators."""

from __future__ import annotations

import ast
import inspect
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    design_lint_candidate_aggregation,
    design_lint_evaluator,
)
from kicad_tooling.hwrepo.design_lint_bus_inputs import BusCandidateInputs
from kicad_tooling.hwrepo.design_lint_component_candidates import (
    ComponentCandidateScanResult,
    ComponentTopologyCandidateInputs,
    scan_component_candidates,
)
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_mapped_coverage_candidates import (
    MappedCoverageCandidateInputs,
    MappedCoverageCandidateResult,
    scan_mapped_coverage_candidates,
)
from kicad_tooling.hwrepo.design_lint_mapped_topology_coverage import (
    mapped_topology_coverage_runs,
)
from kicad_tooling.hwrepo.design_lint_mapped_topology_results import (
    MappedTopologyFindingCounts,
)
from tests.lint_architecture_support import (
    HWREPO,
    IMPLEMENTATION_MAX_LINES,
    line_count,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]


def test_control_and_digital_peer_rule_refs_point_to_their_owners() -> None:
    catalog = HWREPO / "design-lint-rules.json"
    text = catalog.read_text(encoding="utf-8")

    assert "kicad_tooling/hwrepo/control_inputs.py#" not in text
    assert "kicad_tooling/hwrepo/control_input_inventory.py#unconnected_control_inputs" in text
    assert (
        "kicad_tooling/hwrepo/control_input_bias.py#control_input_bias_heuristic_coverage" in text
    )
    assert "kicad_tooling/hwrepo/digital_peer_voltage_review.py#" not in text
    assert (
        "kicad_tooling/hwrepo/digital_peer_voltage_scan.py#unmapped_spi_peer_voltage_reviews"
        in text
    )
    assert (
        "kicad_tooling/hwrepo/digital_peer_voltage_scan.py#unmapped_serial_peer_voltage_reviews"
        in text
    )


def test_i2c_pullup_typed_boundary_has_one_theme_owner() -> None:
    typed_inputs = HWREPO / "i2c_pullup_inputs.py"
    typed_service = HWREPO / "design_lint_i2c_pullup_candidates.py"
    legacy_adapter = HWREPO / "design_lint_i2c_candidates.py"

    assert line_count(typed_inputs) < IMPLEMENTATION_MAX_LINES
    assert line_count(typed_service) < IMPLEMENTATION_MAX_LINES
    input_tree = ast.parse(typed_inputs.read_text(encoding="utf-8"))
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "I2cPullupSnifferInput"
        for node in input_tree.body
    )
    adapter_tree = ast.parse(legacy_adapter.read_text(encoding="utf-8"))
    adapter_imports = {
        node.module: {alias.name for alias in node.names}
        for node in adapter_tree.body
        if isinstance(node, ast.ImportFrom)
    }
    assert "I2cPullupSnifferInput" in adapter_imports["i2c_pullup_inputs"]


def test_i2c_address_input_replaces_separate_bus_arguments() -> None:
    typed_inputs = HWREPO / "i2c_address_inputs.py"
    bus_inputs = HWREPO / "design_lint_bus_inputs.py"
    aggregator = HWREPO / "design_lint_candidate_aggregation.py"
    facade = HWREPO / "design_lint_bus_candidates.py"

    assert line_count(typed_inputs) < IMPLEMENTATION_MAX_LINES
    assert line_count(bus_inputs) < IMPLEMENTATION_MAX_LINES
    input_tree = ast.parse(typed_inputs.read_text(encoding="utf-8"))
    assert any(
        isinstance(node, ast.ClassDef) and node.name == "I2cAddressCandidateInput"
        for node in input_tree.body
    )
    aggregator_tree = ast.parse(aggregator.read_text(encoding="utf-8"))
    bus_calls = (
        node
        for node in ast.walk(aggregator_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_bus_candidates"
    )
    (bus_call,) = bus_calls
    assert len(bus_call.args) == 1
    facade_tree = ast.parse(facade.read_text(encoding="utf-8"))
    bus_function = next(
        node
        for node in facade_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "bus_candidates"
    )
    assert [argument.arg for argument in bus_function.args.args] == ["inputs"]
    assert not bus_function.args.kwonlyargs
    route_parameters = inspect.signature(BusCandidateInputs).parameters
    assert all(
        route_parameters[name].default is inspect.Parameter.empty
        for name in ("observed", "i2c_address", "i2c_pullup")
    )


def test_public_lint_compatibility_signatures_do_not_grow() -> None:
    candidate_parameters = inspect.signature(
        design_lint_candidate_aggregation.candidates
    ).parameters
    evaluator_parameters = inspect.signature(design_lint_evaluator.evaluate).parameters
    typed_evaluation_parameters = inspect.signature(DesignLintEvaluationRequest).parameters

    assert len(candidate_parameters) <= 49, (
        "Route new lint evidence through a typed theme input instead of widening "
        "the candidate compatibility API."
    )
    assert len(evaluator_parameters) <= 33, (
        "Route new lint evidence through prepared typed inputs instead of widening "
        "the evaluator compatibility API."
    )
    for name in (
        "electrical_contract_source_identity",
        "current_stm32_ioc_source_hashes",
        "current_interface_catalog_source_identity",
    ):
        assert name not in evaluator_parameters
        assert name in typed_evaluation_parameters


@pytest.mark.rule_gate_integrity
def test_mapped_topology_coverage_consumes_owner_result_counts() -> None:
    coverage_parameters = inspect.signature(mapped_topology_coverage_runs).parameters
    coverage_types = get_type_hints(mapped_topology_coverage_runs)
    owners = (
        "design_lint_component_candidates.py",
        "design_lint_mapped_coverage_candidates.py",
        "design_lint_mapped_topology_coverage.py",
        "design_lint_mapped_topology_results.py",
    )

    assert "finding_counts" in coverage_parameters
    assert "candidates" not in coverage_parameters
    assert coverage_types["finding_counts"] is MappedTopologyFindingCounts
    assert all(line_count(HWREPO / name) < IMPLEMENTATION_MAX_LINES for name in owners)
    assert "def scan_component_candidates(" in (HWREPO / owners[0]).read_text(encoding="utf-8")
    mapped_source = (HWREPO / owners[1]).read_text(encoding="utf-8")
    assert "def scan_mapped_coverage_candidates(" in mapped_source
    assert "def mapped_coverage_candidates(" in mapped_source
    assert get_type_hints(scan_component_candidates) == {
        "inputs": ComponentTopologyCandidateInputs,
        "return": ComponentCandidateScanResult,
    }
    assert get_type_hints(scan_mapped_coverage_candidates) == {
        "inputs": MappedCoverageCandidateInputs,
        "return": MappedCoverageCandidateResult,
    }
    for filename in (
        "design_lint_candidate_aggregation.py",
        "design_lint_candidate_results.py",
        "design_lint_mapped_topology_coverage.py",
    ):
        tree = ast.parse((HWREPO / filename).read_text(encoding="utf-8"))
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "design_lint_mapped_topology_results"
            and any(alias.name == "MappedTopologyFindingCounts" for alias in node.names)
            for node in ast.walk(tree)
        )
