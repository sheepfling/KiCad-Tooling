"""Guard ownership of PCB component inventory and value review models."""

from __future__ import annotations

import ast
import inspect
from dataclasses import fields, is_dataclass
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo import (
    models as shared_models,
)
from kicad_tooling.hwrepo import (
    pcb_component_inventory,
    pcb_component_inventory_models,
    pcb_component_population,
    pcb_component_values,
    pcb_variant_population_capture,
    pcb_variant_presence_probe,
)
from kicad_tooling.hwrepo.design_lint_pcb_component_inventory_scan import (
    PcbComponentInventoryRuleModes,
    scan_pcb_component_inventory,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, REPO_ROOT
from tests.lint_architecture_support import line_count as _line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.architecture]


def test_pcb_inventory_scan_receives_the_resolved_rule_modes_as_one_record() -> None:
    parameter_types = get_type_hints(scan_pcb_component_inventory)
    parameter_names = set(inspect.signature(scan_pcb_component_inventory).parameters)
    individual_modes = {
        "inventory_mode",
        "population_mode",
        "value_mode",
        "pad_net_mode",
        "board_only_mode",
        "required_fitted_reference_mode",
    }
    geometry_tree = ast.parse(
        (HWREPO / "design_lint_pcb_geometry_scan.py").read_text(encoding="utf-8")
    )
    scan_call = next(
        node
        for node in ast.walk(geometry_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "scan_pcb_component_inventory"
    )
    keywords = {keyword.arg: keyword.value for keyword in scan_call.keywords}

    assert parameter_types["rule_modes"] is PcbComponentInventoryRuleModes
    assert "rule_modes" in parameter_names
    assert not individual_modes & parameter_names
    assert ast.unparse(keywords["rule_modes"]) == "inventory_modes"
    assert ast.unparse(keywords["required_fitted_reference_map"]) == (
        "policy.pcb_required_fitted_reference_map"
    )


def test_pcb_inventory_evaluator_receives_grouped_source_and_policy_inputs() -> None:
    input_type = pcb_component_inventory.PcbComponentInventoryCoverageInput
    source_type = pcb_component_inventory.PcbComponentInventorySourceIdentity
    modes_type = pcb_component_inventory.PcbComponentInventoryRuleModes
    evaluator = pcb_component_inventory.evaluate_component_inventory_coverage

    assert modes_type is PcbComponentInventoryRuleModes
    assert modes_type.__module__.endswith("pcb_component_inventory")
    assert get_type_hints(evaluator)["inputs"] is input_type
    assert tuple(inspect.signature(evaluator).parameters) == ("inputs",)
    assert tuple(field.name for field in fields(input_type)) == (
        "netlist",
        "snapshot",
        "source_identity",
        "rule_modes",
        "required_fitted_reference_map",
        "variant_population",
    )
    assert tuple(field.name for field in fields(source_type)) == (
        "netlist_sha256",
        "board_path",
        "board_sha256",
        "snapshot_path",
        "snapshot_sha256",
        "probe_sha256",
    )
    for record in (input_type, source_type, modes_type):
        assert is_dataclass(record)
        assert record.__dataclass_params__.frozen
        assert "__slots__" in record.__dict__

    scan_source = (HWREPO / "design_lint_pcb_component_inventory_scan.py").read_text(
        encoding="utf-8"
    )
    scan_tree = ast.parse(scan_source)
    scan_function = next(
        node
        for node in scan_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "scan_pcb_component_inventory"
    )
    calls = [
        node
        for node in ast.walk(scan_function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "evaluate_component_inventory_coverage"
    ]
    assert len(calls) == 1
    assert len(calls[0].args) == 1
    assert not calls[0].keywords
    assert isinstance(calls[0].args[0], ast.Call)
    assert isinstance(calls[0].args[0].func, ast.Name)
    assert calls[0].args[0].func.id == "PcbComponentInventoryCoverageInput"


def test_pcb_population_review_keeps_its_model_and_predicate_in_the_pcb_theme() -> None:
    model = pcb_component_inventory_models.PcbPopulationMismatch
    evidence_model = pcb_component_inventory_models.PcbVariantPopulationEvidence
    coverage_model = pcb_component_inventory_models.PcbVariantPopulationCoverage
    owner = pcb_component_population

    assert model.__module__.endswith("pcb_component_inventory_models")
    assert not hasattr(shared_models, "PcbPopulationMismatch")
    assert evidence_model.__module__.endswith("pcb_component_inventory_models")
    assert coverage_model.__module__.endswith("pcb_component_inventory_models")
    assert not hasattr(shared_models, "PcbVariantPopulationEvidence")
    assert not hasattr(shared_models, "PcbVariantPopulationCoverage")
    assert _line_count(HWREPO / "pcb_component_population.py") < IMPLEMENTATION_MAX_LINES
    assert _line_count(HWREPO / "pcb_variant_population_capture.py") < IMPLEMENTATION_MAX_LINES
    assert _line_count(HWREPO / "design_lint_pcb_component_inventory_scan.py") < (
        IMPLEMENTATION_MAX_LINES
    )
    assert _line_count(HWREPO / "pcb_variant_probe.py.in") < IMPLEMENTATION_MAX_LINES
    assert _line_count(REPO_ROOT / "kicad_tooling/ci_hosted_pcb_variant_population_fixture.py") < (
        IMPLEMENTATION_MAX_LINES
    )
    assert callable(owner.compare_schematic_pcb_population)
    assert callable(owner.compare_variant_population_source)
    assert callable(pcb_variant_population_capture.capture_variant_population)
    assert callable(pcb_variant_population_capture.run_variant_native_command)
    assert callable(pcb_variant_presence_probe.capture_variant_presence_probe)

    catalog = (HWREPO / "design-lint-rules.json").read_text(encoding="utf-8")
    assert (
        '"implementation_owner": "kicad_tooling/hwrepo/pcb_component_population.py#'
        'compare_schematic_pcb_population"'
    ) in catalog
    assert "compare_variant_population_source" in catalog
    assert "capture_variant_population" in catalog


def test_variant_probe_route_uses_typed_theme_owned_json_contracts() -> None:
    models = pcb_component_inventory_models
    request_model = models.PcbVariantProbeRequest
    snapshot_model = models.PcbVariantProbeSnapshot
    presence_model = models.PcbVariantProbePresence
    artifact_model = models.PcbVariantProbeArtifact
    receipt_model = models.PcbVariantProbeReceipt

    for model in (request_model, snapshot_model, presence_model, artifact_model, receipt_model):
        assert model.__module__.endswith("pcb_component_inventory_models")
        assert not hasattr(shared_models, model.__name__)

    assert tuple(request_model.model_fields) == (
        "schema_version",
        "board_sha256",
        "project_sha256",
        "variants",
    )
    assert tuple(snapshot_model.model_fields) == tuple(request_model.model_fields)
    assert tuple(receipt_model.model_fields) == (
        "probe",
        "request",
        "request_sha256_before_execution",
        "snapshot",
        "command",
    )
    source = (HWREPO / "pcb_variant_presence_probe.py").read_text(encoding="utf-8")
    assert "PcbVariantProbeRequest" in source
    assert "PcbVariantProbeSnapshot" in source
    assert "capture_variant_probe_snapshot(" in source
    assert "JsonValue" not in source
    assert _line_count(HWREPO / "pcb_component_inventory_models.py") < IMPLEMENTATION_MAX_LINES
    assert _line_count(HWREPO / "pcb_variant_presence_probe.py") < IMPLEMENTATION_MAX_LINES


def test_pcb_value_review_keeps_its_predicate_in_a_focused_pcb_module() -> None:
    model = pcb_component_inventory_models.PcbComponentValueMismatch
    owner = pcb_component_values

    assert model.__module__.endswith("pcb_component_inventory_models")
    assert not hasattr(shared_models, "PcbComponentValueMismatch")
    assert _line_count(HWREPO / "pcb_component_values.py") < IMPLEMENTATION_MAX_LINES
    assert callable(owner.compare_schematic_pcb_values)

    catalog = (HWREPO / "design-lint-rules.json").read_text(encoding="utf-8")
    assert (
        '"implementation_owner": "kicad_tooling/hwrepo/pcb_component_values.py#'
        'compare_schematic_pcb_values"'
    ) in catalog
