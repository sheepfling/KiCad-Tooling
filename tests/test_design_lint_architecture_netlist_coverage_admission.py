"""Guard theme-owned admission for netlist-bound heuristic coverage."""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import fields
from pathlib import Path
from typing import Any, get_type_hints

import pytest

from kicad_tooling.hwrepo.control_input_bias import (
    ControlInputBiasCoverageRequest,
    ControlInputBiasCoverageResolution,
    resolve_control_input_bias_coverage,
)
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_pcb_evaluation_preparation import (
    DesignLintPcbEvaluationPreparation,
    DesignLintPcbEvaluationPreparationRequest,
    prepare_pcb_evaluation,
)
from kicad_tooling.hwrepo.electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
)
from kicad_tooling.hwrepo.i2c_pullup_heuristics import (
    I2cPullupCoverageRequest,
    I2cPullupCoverageResolution,
    resolve_i2c_pullup_coverage,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.architecture,
]

_ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(
    ("request_type", "resolution_type", "resolver", "coverage_argument"),
    (
        (
            ControlInputBiasCoverageRequest,
            ControlInputBiasCoverageResolution,
            resolve_control_input_bias_coverage,
            "request.control_input_bias_coverage",
        ),
        (
            I2cPullupCoverageRequest,
            I2cPullupCoverageResolution,
            resolve_i2c_pullup_coverage,
            "request.i2c_pullup_heuristic_coverage",
        ),
    ),
)
def test_evaluation_preparation_uses_each_theme_owned_admission_request(
    request_type: type[Any],
    resolution_type: type[Any],
    resolver: Callable[..., Any],
    coverage_argument: str,
) -> None:
    assert {item.name for item in fields(request_type)} == {
        "coverage",
        "current_netlist_sha256",
        "current_electrical_contract_source",
    }
    assert {item.name for item in fields(resolution_type)} == {"coverage", "binding_issue"}
    assert request_type.__module__ == resolver.__module__
    assert get_type_hints(resolver)["request"] is request_type
    assert get_type_hints(resolver)["return"] is resolution_type

    preparation_path = _ROOT / "kicad_tooling/hwrepo/design_lint_evaluation_preparation.py"
    tree = ast.parse(preparation_path.read_text(encoding="utf-8"))
    request_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == request_type.__name__
    ]
    resolver_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == resolver.__name__
    ]
    assert len(request_calls) == len(resolver_calls) == 1
    request_arguments = {
        keyword.arg: ast.unparse(keyword.value) for keyword in request_calls[0].keywords
    }
    assert request_arguments == {
        "coverage": coverage_argument,
        "current_netlist_sha256": "coach.netlist_sha256",
        "current_electrical_contract_source": "request.electrical_contract_source_identity",
    }
    assert len(resolver_calls[0].args) == 1
    assert resolver_calls[0].args[0] is request_calls[0]


def test_project_inspection_routes_the_configured_contract_identity_into_evaluation() -> None:
    assert get_type_hints(DesignLintEvaluationRequest)["electrical_contract_source_identity"] == (
        ElectricalContractSourceIdentity | None
    )
    inspection_path = _ROOT / "kicad_tooling/hwrepo/design_lint_project_inspection.py"
    tree = ast.parse(inspection_path.read_text(encoding="utf-8"))
    evaluation_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "DesignLintEvaluationRequest"
    ]
    primary_call = next(
        node
        for node in evaluation_calls
        if any(keyword.arg == "control_input_bias_coverage" for keyword in node.keywords)
    )
    arguments = {keyword.arg: ast.unparse(keyword.value) for keyword in primary_call.keywords}
    assert arguments["electrical_contract_source_identity"] == (
        "electrical_contract_source_identity"
    )

    identity_constructors = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "ElectricalContractSourceIdentity"
    ]
    assert len(identity_constructors) == 1
    identity_arguments = {
        keyword.arg: ast.unparse(keyword.value) for keyword in identity_constructors[0].keywords
    }
    assert identity_arguments == {
        "path": "repo_path(root, config.electrical).relative_to(root).as_posix()",
        "sha256": "digest(repo_path(root, config.electrical))",
    }


def test_pcb_coverage_preparation_has_a_theme_owned_typed_route() -> None:
    assert {item.name for item in fields(DesignLintPcbEvaluationPreparationRequest)} == {
        "policy",
        "policy_indexes",
        "project_kind",
        "source_hashes",
        "netlist_sha256",
        "input_coverage",
        "mapped_coverage",
        "component_inventory_coverage",
        "dru_rule_candidates",
        "native_drc_candidates",
    }
    assert get_type_hints(prepare_pcb_evaluation)["request"] is (
        DesignLintPcbEvaluationPreparationRequest
    )
    assert get_type_hints(prepare_pcb_evaluation)["return"] is (DesignLintPcbEvaluationPreparation)

    preparation_path = _ROOT / "kicad_tooling/hwrepo/design_lint_evaluation_preparation.py"
    preparation_tree = ast.parse(preparation_path.read_text(encoding="utf-8"))
    owner_path = _ROOT / "kicad_tooling/hwrepo/design_lint_pcb_evaluation_preparation.py"
    owner_tree = ast.parse(owner_path.read_text(encoding="utf-8"))
    preparation_calls = [
        node
        for node in ast.walk(preparation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "prepare_pcb_evaluation"
    ]
    assert len(preparation_calls) == 1
    assert isinstance(preparation_calls[0].args[0], ast.Call)
    assert isinstance(preparation_calls[0].args[0].func, ast.Name)
    assert preparation_calls[0].args[0].func.id == "DesignLintPcbEvaluationPreparationRequest"

    owner_calls = {
        node.func.id
        for node in ast.walk(owner_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    preparation_calls_by_name = {
        node.func.id
        for node in ast.walk(preparation_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert {
        "normalize_pcb_input_coverage_policy",
        "normalize_pcb_mapped_coverage_policy",
        "PcbCandidateInputs",
    } <= owner_calls
    assert (
        not {
            "normalize_pcb_input_coverage_policy",
            "normalize_pcb_mapped_coverage_policy",
            "PcbCandidateInputs",
        }
        & preparation_calls_by_name
    )
