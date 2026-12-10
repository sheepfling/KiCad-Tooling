"""Keep STM32/CubeMX models owned by the interface theme."""

from __future__ import annotations

import ast
from collections.abc import Set as AbstractSet
from pathlib import Path
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo import (
    design_lint_stm32_candidate_evidence,
    model_primitives,
    stm32_pin_map_models,
)
from kicad_tooling.hwrepo import models as shared_models
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]

MODEL_NAMES = frozenset(
    {
        "Stm32PinRequirement",
        "Stm32PinExclusion",
        "Stm32CubeMxPinMap",
        "Stm32PinMapMismatch",
        "Stm32UnmappedDevice",
        "Stm32PinMapCoverageReport",
    }
)
INTERNAL_MODEL_NAMES = frozenset({"Stm32PinMapCoverageResolution"})

MODEL_CONSUMERS = MappingProxyType(
    {
        HWREPO / "stm32_pin_map.py": frozenset(
            {
                "Stm32CubeMxPinMap",
                "Stm32PinMapMismatch",
                "Stm32UnmappedDevice",
            }
        ),
        HWREPO / "design_lint_stm32_coverage.py": frozenset(
            {
                "Stm32PinMapCoverageReport",
                "Stm32PinMapCoverageResolution",
                "Stm32PinMapMismatch",
            }
        ),
        HWREPO / "design_lint_stm32_candidates.py": frozenset({"Stm32PinMapCoverageReport"}),
        HWREPO / "design_lint_stm32_candidate_evidence.py": frozenset(
            {
                "Stm32PinMapCoverageReport",
                "Stm32PinMapMismatch",
                "Stm32UnmappedDevice",
            }
        ),
        HWREPO / "design_lint_evaluation_types.py": frozenset({"Stm32PinMapCoverageReport"}),
        HWREPO / "design_lint_evaluator.py": frozenset({"Stm32PinMapCoverageReport"}),
        HWREPO / "design_lint_missing_evidence.py": frozenset({"Stm32PinMapCoverageReport"}),
        HWREPO / "design_lint_candidate_legacy_arguments.py": frozenset(
            {"Stm32PinMapCoverageReport"}
        ),
        HWREPO / "design_lint_report_models.py": frozenset({"Stm32PinMapCoverageReport"}),
        HWREPO.parents[0] / "ci_hosted_stm32_pin_map.py": frozenset(
            {
                "Stm32CubeMxPinMap",
                "Stm32PinExclusion",
                "Stm32PinRequirement",
            }
        ),
    }
)


def _imported_names(tree: ast.Module, module_suffix: str) -> set[str]:
    return {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and (node.module == module_suffix or node.module.endswith(f".{module_suffix}"))
        for alias in node.names
    }


def test_stm32_models_have_a_theme_owner_and_compatibility_exports() -> None:
    owner = HWREPO / "stm32_pin_map_models.py"
    owner_tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    owner_definitions = {node.name for node in owner_tree.body if isinstance(node, ast.ClassDef)}
    registry = HWREPO / "models.py"
    registry_tree = ast.parse(registry.read_text(encoding="utf-8"), filename=registry.name)
    registry_definitions = {
        node.name for node in registry_tree.body if isinstance(node, ast.ClassDef)
    }

    assert MODEL_NAMES <= owner_definitions
    assert INTERNAL_MODEL_NAMES <= owner_definitions
    assert not (MODEL_NAMES & registry_definitions)
    assert not (INTERNAL_MODEL_NAMES & registry_definitions)
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    for name in MODEL_NAMES:
        assert getattr(shared_models, name) is getattr(stm32_pin_map_models, name)
    assert shared_models.Stm32PortPin is model_primitives.Stm32PortPin
    assert shared_models.Stm32SymbolPin is model_primitives.Stm32SymbolPin


@pytest.mark.evidence_lint
def test_stm32_candidate_evidence_has_a_bounded_theme_owner() -> None:
    evidence_owner = HWREPO / "design_lint_stm32_candidate_evidence.py"
    candidates = HWREPO / "design_lint_stm32_candidates.py"
    assert line_count(evidence_owner) < IMPLEMENTATION_MAX_LINES
    evidence_tree = ast.parse(evidence_owner.read_text(encoding="utf-8"))
    candidate_tree = ast.parse(candidates.read_text(encoding="utf-8"))
    assert {node.name for node in evidence_tree.body if isinstance(node, ast.ClassDef)} >= {
        "Stm32UnmappedDeviceFindingEvidence",
        "Stm32PinMapMismatchFindingEvidence",
        "Stm32PinMapCandidate",
    }
    assert all(
        keyword.arg != "evidence"
        for node in ast.walk(candidate_tree)
        if isinstance(node, ast.Call)
        for keyword in node.keywords
    )
    assert design_lint_stm32_candidate_evidence.Stm32PinMapCandidate.__module__ == (
        design_lint_stm32_candidate_evidence.__name__
    )


@pytest.mark.evidence_lint
def test_stm32_nested_source_identity_has_one_shared_owner() -> None:
    identity_owner = HWREPO / "stm32_pin_map_evidence_identity.py"
    identity_tree = ast.parse(identity_owner.read_text(encoding="utf-8"))
    assert line_count(identity_owner) < IMPLEMENTATION_MAX_LINES
    assert any(
        isinstance(node, ast.FunctionDef)
        and node.name == "stm32_pin_map_coverage_row_identity_issue"
        for node in identity_tree.body
    )

    report_validator = HWREPO / "design_lint_report_stm32_evidence_validation.py"
    coverage_resolver = HWREPO / "design_lint_stm32_coverage.py"
    for consumer in (report_validator, coverage_resolver):
        source = consumer.read_text(encoding="utf-8")
        assert "from .stm32_pin_map_evidence_identity import" in source
        assert "stm32_pin_map_coverage_row_identity_issue(" in source


def test_stm32_regressions_are_plain_pytest_functions() -> None:
    suites = (
        Path(__file__).with_name("test_stm32_pin_map.py"),
        Path(__file__).with_name("test_stm32_pin_map_coverage.py"),
    )
    trees = tuple(
        ast.parse(suite.read_text(encoding="utf-8"), filename=suite.name) for suite in suites
    )
    tests = [
        node
        for tree in trees
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    ]
    unittest_imports = [
        node
        for tree in trees
        for node in tree.body
        if isinstance(node, ast.Import) and any(alias.name == "unittest" for alias in node.names)
    ]
    unittest_classes = [
        node
        for tree in trees
        for node in tree.body
        if isinstance(node, ast.ClassDef)
        and any("TestCase" in ast.unparse(base) for base in node.bases)
    ]

    assert len(tests) >= 12
    assert all(line_count(suite) < IMPLEMENTATION_MAX_LINES for suite in suites)
    assert not unittest_imports
    assert not unittest_classes


@pytest.mark.parametrize(("consumer", "expected_models"), MODEL_CONSUMERS.items())
def test_stm32_services_import_models_from_owner(
    consumer: Path, expected_models: AbstractSet[str]
) -> None:
    tree = ast.parse(consumer.read_text(encoding="utf-8"), filename=consumer.name)
    owner_imports = _imported_names(tree, "stm32_pin_map_models")
    facade_imports = _imported_names(tree, "models")

    assert expected_models <= owner_imports, consumer.name
    assert not (MODEL_NAMES & facade_imports), consumer.name


def test_stm32_pin_comparison_uses_the_canonical_native_assignment_index() -> None:
    owner = HWREPO / "stm32_pin_map.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    comparison = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "stm32_pin_map_mismatches"
    )
    calls = [ast.unparse(node.func) for node in ast.walk(comparison) if isinstance(node, ast.Call)]
    keyword_annotations = {
        argument.arg: ast.unparse(argument.annotation)
        for argument in comparison.args.kwonlyargs
        if argument.annotation is not None
    }
    observed_net_reads = [
        node
        for node in ast.walk(comparison)
        if isinstance(node, ast.Attribute)
        and node.attr == "nets"
        and isinstance(node.value, ast.Name)
        and node.value.id == "observed"
    ]

    assert {"NetlistPinNetIndex", "netlist_pin_net_index", "netlist_pin_nets_sorted"} <= (
        _imported_names(tree, "netlist_pin_assignments")
    )
    assert calls.count("netlist_pin_net_index") == 1
    assert calls.count("netlist_pin_nets_sorted") == 1
    assert keyword_annotations["pin_nets"] == "NetlistPinNetIndex | None"
    assert not observed_net_reads
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES


def test_stm32_scan_shares_one_index_across_all_authored_maps() -> None:
    coordinator = HWREPO / "design_lint_stm32_coverage.py"
    tree = ast.parse(coordinator.read_text(encoding="utf-8"), filename=coordinator.name)
    scan = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "scan_stm32_pin_maps"
    )
    index_builds = [
        node
        for node in ast.walk(scan)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "netlist_pin_net_index"
    ]
    mismatch_calls = [
        node
        for node in ast.walk(scan)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "stm32_pin_map_mismatches"
    ]
    typed_index_bindings = [
        node
        for node in ast.walk(scan)
        if isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "pin_nets"
        and ast.unparse(node.annotation) == "NetlistPinNetIndex"
        and isinstance(node.value, ast.Call)
        and ast.unparse(node.value.func) == "netlist_pin_net_index"
    ]

    assert {"NetlistPinNetIndex", "netlist_pin_net_index"} <= _imported_names(
        tree, "netlist_pin_assignments"
    )
    assert len(index_builds) == 1
    assert len(typed_index_bindings) == 1
    assert typed_index_bindings[0] in scan.body
    source_capture = next(node for node in scan.body if isinstance(node, ast.Try))
    assert scan.body.index(typed_index_bindings[0]) < scan.body.index(source_capture)
    assert len(mismatch_calls) == 1
    assert any(
        keyword.arg == "pin_nets"
        and isinstance(keyword.value, ast.Name)
        and keyword.value.id == "pin_nets"
        for keyword in mismatch_calls[0].keywords
    )
