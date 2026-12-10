"""Keep remaining shared records in domain owners with stable legacy exports."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from kicad_tooling.hwrepo import (
    ci_check_models,
    ci_matrix_models,
    fault_probe_models,
    model_primitives,
    models,
    netlist_identity_models,
    schematic_text_metrics_models,
)

pytestmark = pytest.mark.architecture

ROOT = Path(__file__).parents[1]
HWREPO = ROOT / "kicad_tooling/hwrepo"
REGISTRY = HWREPO / "models.py"

OWNERS = {
    "ci_check_models.py": {
        "UnitTestReport",
        "SkippedCheck",
        "FailedCheck",
    },
    "ci_matrix_models.py": {"MatrixEntry", "CiMatrix"},
    "fault_probe_models.py": {"FaultProbeCase", "FaultProbeReport"},
    "netlist_identity_models.py": {"NetlistIdentityReport"},
    "schematic_text_metrics_models.py": {"SchematicTextMetricsResource"},
}

SCHEMA_SHA256 = {
    "SchematicTextMetricsResource": "de5931231fc522042752fb62b2e4a5c8b85a586615c097a7622f6670f449f8c1",
    "NetlistIdentityReport": "c7daccf1f2004c6f292acfe71eb19a299bb9e429c9409d7e12d1240cc68b91fe",
    "MatrixEntry": "1f49494a32a4702c5e058343366a98b3691064d904a7b990b9125e1022259669",
    "CiMatrix": "336ce474e6c98b164c92393fec110b14786cf2ad9ba2377ae45e399b8d96eb98",
    "FaultProbeCase": "1c1718d6431b0213951348b40a4056a7a0b6dff8a81b59a5d6dcb75a3c350e6e",
    "FaultProbeReport": "18505c149abff6b713f14d575361b0b8139f5e863fe68a951559ad5a4cda41d7",
    "UnitTestReport": "8897377383b638cddfa88b53b550dd42c512a8e13e97653f0a27123419aeb4dd",
    "SkippedCheck": "e8c38007a767064f2f2f6443977d41ed8fa612ea5bcef0fa3d0f62fe0cc710c5",
    "FailedCheck": "59f757eb8e9d70fd3046b58142165816787f7ce28a1fec8a6d7114f2c838f3c9",
}

MODEL_OWNERS = {
    "SchematicTextMetricsResource": schematic_text_metrics_models,
    "NetlistIdentityReport": netlist_identity_models,
    "MatrixEntry": ci_matrix_models,
    "CiMatrix": ci_matrix_models,
    "FaultProbeCase": fault_probe_models,
    "FaultProbeReport": fault_probe_models,
    "UnitTestReport": ci_check_models,
    "SkippedCheck": ci_check_models,
    "FailedCheck": ci_check_models,
}

PRIMITIVE_COMPATIBILITY_EXPORTS = {
    "Digest",
    "Identifier",
    "NetName",
    "Reference",
    "RepositoryPath",
}


def _imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def _schema_sha256(model: type[BaseModel]) -> str:
    schema = json.dumps(model.model_json_schema(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(schema.encode("utf-8")).hexdigest()


def test_legacy_records_have_small_primitive_only_owners() -> None:
    expected_imports = {
        "ci_check_models.py": {"typing", "model_primitives"},
        "ci_matrix_models.py": {"model_primitives"},
        "fault_probe_models.py": {"typing", "model_primitives"},
        "netlist_identity_models.py": {
            "collections.abc",
            "typing",
            "model_primitives",
        },
        "schematic_text_metrics_models.py": {
            "collections.abc",
            "typing",
            "pydantic",
            "model_primitives",
        },
    }
    for filename, names in OWNERS.items():
        owner = HWREPO / filename
        tree = ast.parse(owner.read_text(encoding="utf-8"), filename=filename)
        definitions = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
        assert definitions == names
        assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
        assert _imports(owner) == expected_imports[filename]

    registry_tree = ast.parse(REGISTRY.read_text(encoding="utf-8"), filename="models.py")
    assert not [node.name for node in registry_tree.body if isinstance(node, ast.ClassDef)]


def test_production_services_import_extracted_records_from_their_owners() -> None:
    owner_imports = {
        ROOT / "kicad_tooling/ci_matrix.py": (
            "hwrepo.ci_matrix_models",
            {"CiMatrix", "MatrixEntry"},
        ),
        ROOT / "kicad_tooling/fault_probe.py": (
            "hwrepo.fault_probe_models",
            {"FaultProbeCase", "FaultProbeReport"},
        ),
        HWREPO / "product_netlist_identity.py": (
            "netlist_identity_models",
            {
                "NetlistComponentIndex",
                "NetlistComponentIndexBuilder",
                "NetlistFieldName",
                "NetlistIdentityReport",
            },
        ),
        HWREPO / "schematic_text_geometry.py": (
            "schematic_text_metrics_models",
            {"SchematicTextMetricsResource"},
        ),
    }
    model_names = (
        set(MODEL_OWNERS)
        | PRIMITIVE_COMPATIBILITY_EXPORTS
        | {"NetlistComponentIndex", "NetlistComponentIndexBuilder", "NetlistFieldName"}
    )
    for path, (owner_module, expected_names) in owner_imports.items():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        imports = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module == owner_module
            for alias in node.names
        }
        assert expected_names <= imports <= model_names, path

    misplaced: list[str] = []
    for source_root in (ROOT / "kicad_tooling", ROOT / "scripts"):
        for path in source_root.rglob("*.py"):
            if path == REGISTRY:
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.ImportFrom) or node.module not in {
                    "models",
                    "hwrepo.models",
                    "kicad_tooling.hwrepo.models",
                }:
                    continue
                misplaced.extend(
                    f"{path.relative_to(ROOT)}:{node.lineno}:{alias.name}"
                    for alias in node.names
                    if alias.name in model_names
                )
    assert not misplaced, "Import records from their owner: " + "; ".join(misplaced)

    primitive_consumers = {
        ROOT / "kicad_tooling/hwrepo/connector_coverage.py": {"Reference", "RepositoryPath"},
        ROOT / "kicad_tooling/hwrepo/control_input_bias.py": {"Digest"},
        ROOT / "kicad_tooling/hwrepo/design_lint_component_coverage.py": {"Digest"},
        ROOT / "kicad_tooling/hwrepo/design_lint_evaluation_types.py": {"Digest", "RepositoryPath"},
        ROOT / "kicad_tooling/hwrepo/design_lint_pcb_coverage_common.py": {"Digest"},
        ROOT / "kicad_tooling/hwrepo/design_lint_pcb_layout_coverage.py": {"Digest"},
        ROOT / "kicad_tooling/hwrepo/design_lint_pcb_measurement_coverage.py": {"Digest"},
        ROOT / "kicad_tooling/hwrepo/design_lint_peer_evaluation.py": {"Digest"},
        ROOT / "kicad_tooling/hwrepo/differential_pair_names.py": {"NetName", "Reference"},
        ROOT / "kicad_tooling/hwrepo/external_protection.py": {"Digest"},
        ROOT / "kicad_tooling/hwrepo/i2c_pullup_heuristics.py": {"Digest"},
        ROOT / "kicad_tooling/hwrepo/mcp_new_workflows.py": {"Digest"},
        ROOT / "kicad_tooling/hwrepo/mcp_workflow_paths.py": {"Identifier"},
    }
    for path, expected_names in primitive_consumers.items():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        imported = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module == "model_primitives"
            for alias in node.names
        }
        assert expected_names <= imported, path


def test_product_netlist_comparison_uses_the_owned_read_only_index() -> None:
    owner_tree = ast.parse((HWREPO / "netlist_identity_models.py").read_text(encoding="utf-8"))
    owner_aliases = {
        node.target.id: ast.unparse(node.value)
        for node in owner_tree.body
        if isinstance(node, ast.AnnAssign)
        and node.value is not None
        and isinstance(node.target, ast.Name)
        and isinstance(node.annotation, ast.Name)
        and node.annotation.id == "TypeAlias"
    }
    assert owner_aliases == {
        "NetlistComponentFields": "Mapping[NetlistFieldName, str]",
        "NetlistComponentIndex": "Mapping[Reference, NetlistComponentFields]",
        "NetlistComponentIndexBuilder": "dict[Reference, dict[NetlistFieldName, str]]",
    }

    service_path = HWREPO / "product_netlist_identity.py"
    service_tree = ast.parse(service_path.read_text(encoding="utf-8"))
    assert len(service_path.read_text(encoding="utf-8").splitlines()) < 500
    capture = next(
        node
        for node in service_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_capture_netlist_component_index"
    )
    assert isinstance(capture.returns, ast.Name)
    assert ast.unparse(capture.returns) == "NetlistComponentIndex"
    assert "MappingProxyType" in {
        node.func.id
        for node in ast.walk(capture)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    comparison = next(
        node
        for node in service_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "check_project_netlist_capture"
    )
    assert "_capture_netlist_component_index" in {
        node.func.id
        for node in ast.walk(comparison)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }


def test_compatibility_exports_keep_identity_and_pre_move_json_schemas() -> None:
    for name, owner in MODEL_OWNERS.items():
        model = getattr(owner, name)
        assert getattr(models, name) is model
        assert _schema_sha256(model) == SCHEMA_SHA256[name]

    for name in PRIMITIVE_COMPATIBILITY_EXPORTS:
        assert getattr(models, name) is getattr(model_primitives, name)


def test_extracted_contracts_round_trip_without_changing_their_states() -> None:
    matrix_entry = ci_matrix_models.MatrixEntry(
        project="controller",
        image="kicad/kicad:10.0.6",
        kicad_version="10.0.6",
        fault_probes=True,
    )
    fault_case = fault_probe_models.FaultProbeCase(
        id="drc-unrouted",
        status="PASS",
        expected_failing_check="drc",
        observed_status="FAIL",
        observed_returncode=5,
    )
    instances = (
        netlist_identity_models.NetlistIdentityReport(
            status="PASS", assemblies=("controller",), components=2
        ),
        ci_matrix_models.CiMatrix(include=(matrix_entry,)),
        fault_probe_models.FaultProbeReport(cases=(fault_case,), status="PASS"),
        ci_check_models.UnitTestReport(status="PASS", returncode=0),
        ci_check_models.SkippedCheck(reason="Exact native lane was not configured."),
        ci_check_models.FailedCheck(error="The native check failed."),
    )
    for instance in instances:
        restored = type(instance).model_validate_json(instance.model_dump_json())
        assert restored == instance

    resource_path = HWREPO / "schematic-text-metrics.json"
    metrics = schematic_text_metrics_models.SchematicTextMetricsResource.model_validate_json(
        resource_path.read_text(encoding="utf-8")
    )
    restored_metrics = (
        schematic_text_metrics_models.SchematicTextMetricsResource.model_validate_json(
            metrics.model_dump_json()
        )
    )
    assert restored_metrics == metrics
