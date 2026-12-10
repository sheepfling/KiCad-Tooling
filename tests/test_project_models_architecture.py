"""Guard the project-contract owner and registry compatibility boundary."""

from __future__ import annotations

import ast
import hashlib
import json
from operator import setitem
from pathlib import Path
from types import MappingProxyType
from typing import Any, cast

import pytest

from kicad_tooling.hwrepo import models, project_models

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.rule_gate_integrity,
]

_REPOSITORY_ROOT = Path(__file__).parents[1]
_PROJECT_MODEL_NAMES = frozenset(
    {
        "ToolchainRecord",
        "ToolchainsCatalog",
        "ComponentIdentity",
        "ProjectKind",
        "ProjectRecord",
        "CatalogPaths",
        "ProjectRegistry",
        "ComponentContract",
        "IgnoredChecks",
        "PcbValidationContract",
        "PcbOnlyValidationContract",
        "SchematicValidationContract",
        "ProductTraceabilityValidationContract",
        "SystemWiringValidationContract",
        "HarnessInterfaceValidationContract",
        "ProjectValidationContract",
        "ProjectConfig",
        "ProjectDiscovery",
        "ReleaseExportSettings",
        "ProjectManifest",
        "ProjectTestContract",
        "ProjectScaffoldReport",
        "ProjectImportReport",
        "KiCadForeignImportSummary",
        "ImportInventoryCandidate",
        "ImportInventoryReport",
    }
)


def test_project_models_are_bounded_and_depend_on_contract_owners() -> None:
    path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/project_models.py"
    source = path.read_text(encoding="utf-8")
    imported_modules = {
        node.module
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }

    assert len(source.splitlines()) < 500
    assert imported_modules == {
        "collections.abc",
        "enum",
        "typing",
        "pydantic",
        "connector_coverage_models",
        "design_lint_policy_models",
        "model_primitives",
        "netlist_contract_models",
        "report_status",
        "source_state_models",
        "types",
    }


def test_shared_report_status_owner_has_a_narrow_boundary() -> None:
    path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/report_status.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imported_modules = {
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }

    assert len(path.read_text(encoding="utf-8").splitlines()) < 100
    assert imported_modules == {"collections.abc", "typing"}
    assert [node.name for node in tree.body if isinstance(node, ast.FunctionDef)] == [
        "require_pass_fail_status_matches_issues"
    ]


def test_production_modules_import_project_contracts_from_their_owner() -> None:
    tooling_root = _REPOSITORY_ROOT / "kicad_tooling"
    compatibility_registry = tooling_root / "hwrepo/models.py"
    violations: list[str] = []
    for path in tooling_root.rglob("*.py"):
        if path == compatibility_registry:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module not in {
                "models",
                "hwrepo.models",
                "kicad_tooling.hwrepo.models",
            }:
                continue
            imported = _PROJECT_MODEL_NAMES.intersection(alias.name for alias in node.names)
            if imported:
                names = ", ".join(sorted(imported))
                violations.append(f"{path.relative_to(_REPOSITORY_ROOT)}:{node.lineno}: {names}")

    assert not violations, "Production imports must use project_models: " + "; ".join(violations)


def test_registry_exports_and_project_json_contracts_remain_compatible() -> None:
    for name in _PROJECT_MODEL_NAMES:
        assert getattr(models, name) is getattr(project_models, name)

    ignored = project_models.IgnoredChecks(erc=(), drc=())
    identity = project_models.ComponentIdentity(required=False, part_ids=())
    validation = project_models.PcbOnlyValidationContract(
        kind=project_models.ProjectKind.PCB_ONLY,
        expected_ignored_checks=ignored,
    )
    config = project_models.ProjectConfig(
        schema_version="1",
        kind=project_models.ProjectKind.PCB_ONLY,
        assurance_profile="development",
        not_for_manufacture=True,
        project_id="board-1",
        component_identity=identity,
        toolchain_id="kicad-10",
        kicad_version="10.0.5",
        image="example.invalid/kicad:10.0.5",
        project="projects/board-1/board-1.kicad_pro",
        source_roots=("projects/board-1",),
        required_inputs=(),
        validation=validation,
    )

    assert models.ProjectConfig.model_validate_json(config.model_dump_json()) == config
    assert (
        models.ProjectConfig.model_json_schema() == project_models.ProjectConfig.model_json_schema()
    )
    # The contract now exposes the optional thermal-via policy and serializes
    # immutable validation indexes as ordinary JSON objects.
    assert _schema_sha256(project_models.ProjectConfig) == (
        "70e51a36d3398663a7cc5a71aa675ed1d573798e5593097f2f450e09844f0e8f"
    )
    design_lint_schema = project_models.ProjectConfig.model_json_schema()["$defs"][
        "DesignLintPolicy"
    ]
    thermal_map = design_lint_schema["properties"]["pcb_thermal_via_map"]
    assert thermal_map["default"] is None
    assert "pcb_thermal_via_map" not in design_lint_schema.get("required", [])
    assert _schema_sha256(project_models.PcbValidationContract) == (
        "3afe9b657388d8ffdabe3ff9be657d17471bcb507ac19f85e9b1c7133d18550f"
    )
    assert _schema_sha256(project_models.SchematicValidationContract) == (
        "4ed622186f2f1a1772f1b46c045886d53406b73e80e152fa22627dbafd159e83"
    )


def _schema_sha256(model: Any) -> str:
    schema = json.dumps(model.model_json_schema(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(schema.encode("utf-8")).hexdigest()


def test_project_validation_contract_keeps_its_kind_discriminator() -> None:
    field = project_models.ProjectConfig.model_fields["validation"]
    assert field.discriminator == "kind"

    ignored = project_models.IgnoredChecks(erc=(), drc=())
    validation = project_models.PcbOnlyValidationContract(
        kind=project_models.ProjectKind.PCB_ONLY,
        expected_ignored_checks=ignored,
    )
    with pytest.raises(ValueError, match="project kind must match validation contract kind"):
        project_models.ProjectConfig.model_validate(
            {
                "schema_version": "1",
                "kind": project_models.ProjectKind.PCB,
                "assurance_profile": "development",
                "not_for_manufacture": True,
                "project_id": "board-1",
                "component_identity": project_models.ComponentIdentity(
                    required=False,
                    part_ids=(),
                ),
                "toolchain_id": "kicad-10",
                "kicad_version": "10.0.5",
                "image": "example.invalid/kicad:10.0.5",
                "project": "projects/board-1/board-1.kicad_pro",
                "source_roots": ("projects/board-1",),
                "required_inputs": (),
                "validation": validation,
            }
        )


def test_pcb_and_schematic_contract_indexes_are_immutable_json_objects() -> None:
    ignored = project_models.IgnoredChecks(erc=(), drc=())
    pcb_components = {
        "U1": project_models.ComponentContract(
            value="MCU",
            footprint="Package_QFP:LQFP-48",
        )
    }
    pcb_nets = {"USB_D+": ("J1.3", "U1.1")}
    pcb = project_models.PcbValidationContract(
        kind=project_models.ProjectKind.PCB,
        components=pcb_components,
        nets=pcb_nets,
        expected_ignored_checks=ignored,
    )
    pcb_components.clear()
    pcb_nets["USB_D+"] = ("J1.3", "J1.4")

    schematic_components = {
        "U2": project_models.ComponentContract(
            value="Bridge",
            footprint="Package_SO:SOIC-8",
        )
    }
    schematic_nets = {"GND": ("J2.1", "U2.4")}
    schematic = project_models.SchematicValidationContract(
        kind=project_models.ProjectKind.SCHEMATIC,
        components=schematic_components,
        nets=schematic_nets,
        expected_ignored_checks=ignored,
    )
    schematic_components.clear()
    schematic_nets["GND"] = ("J2.1", "J2.2")

    for contract, expected_component, expected_net in (
        (pcb, "U1", "USB_D+"),
        (schematic, "U2", "GND"),
    ):
        assert isinstance(contract.components, MappingProxyType)
        assert isinstance(contract.nets, MappingProxyType)
        assert tuple(contract.components) == (expected_component,)
        assert contract.nets[expected_net]
        for inventory, key in (
            (contract.components, expected_component),
            (contract.nets, expected_net),
        ):
            with pytest.raises(TypeError):
                setitem(cast(Any, inventory), key, {})
        assert type(contract).model_validate_json(contract.model_dump_json()) == contract

    assert pcb.nets["USB_D+"] == ("J1.3", "U1.1")
    assert schematic.nets["GND"] == ("J2.1", "U2.4")
    assert pcb.model_dump(mode="json")["nets"] == {"USB_D+": ["J1.3", "U1.1"]}
    assert schematic.model_dump(mode="json")["nets"] == {"GND": ["J2.1", "U2.4"]}


def test_import_report_defensively_freezes_copy_and_exclusion_inventories() -> None:
    copied = {"board.kicad_pro": "a" * 64}
    excluded = {"preview.png": "unsupported image input"}
    report = project_models.ProjectImportReport(
        status="PASS",
        directory="projects/imported",
        source_project="board.kicad_pro",
        dry_run=True,
        copied_sha256=copied,
        excluded=excluded,
    )

    copied.clear()
    excluded.clear()

    assert report.copied_sha256 == {"board.kicad_pro": "a" * 64}
    assert report.excluded == {"preview.png": "unsupported image input"}
    assert isinstance(report.copied_sha256, MappingProxyType)
    assert isinstance(report.excluded, MappingProxyType)
    for inventory, key in (
        (report.copied_sha256, "board.kicad_pro"),
        (report.excluded, "preview.png"),
    ):
        with pytest.raises(TypeError):
            setitem(cast(Any, inventory), key, "changed")

    serialized = report.model_dump(mode="json")
    assert serialized["copied_sha256"] == {"board.kicad_pro": "a" * 64}
    assert serialized["excluded"] == {"preview.png": "unsupported image input"}
    assert (
        project_models.ProjectImportReport.model_validate_json(report.model_dump_json()) == report
    )


def test_import_report_status_matches_retained_issues() -> None:
    report = project_models.ProjectImportReport(
        status="FAIL",
        directory="projects/imported",
        source_project="board.kicad_pro",
        dry_run=True,
        issues=("Source changed during import preview.",),
    )

    assert (
        project_models.ProjectImportReport.model_validate_json(report.model_dump_json()) == report
    )
    with pytest.raises(ValueError, match="import status must match whether issues were recorded"):
        project_models.ProjectImportReport(
            status="PASS",
            directory="projects/imported",
            source_project="board.kicad_pro",
            dry_run=True,
            issues=("Source changed during import preview.",),
        )
    with pytest.raises(ValueError, match="import status must match whether issues were recorded"):
        project_models.ProjectImportReport(
            status="FAIL",
            directory="projects/imported",
            source_project="board.kicad_pro",
            dry_run=True,
        )


def test_scaffold_report_status_matches_retained_issues() -> None:
    passing = project_models.ProjectScaffoldReport(
        status="PASS",
        directory="projects/new-board",
    )
    failing = project_models.ProjectScaffoldReport(
        status="FAIL",
        directory="new-board",
        issues=("Project directory already exists.",),
    )

    assert (
        project_models.ProjectScaffoldReport.model_validate_json(passing.model_dump_json())
        == passing
    )
    assert (
        project_models.ProjectScaffoldReport.model_validate_json(failing.model_dump_json())
        == failing
    )
    with pytest.raises(ValueError, match="scaffold status must match whether issues were recorded"):
        project_models.ProjectScaffoldReport(
            status="PASS",
            directory="new-board",
            issues=("Project directory already exists.",),
        )
    with pytest.raises(ValueError, match="scaffold status must match whether issues were recorded"):
        project_models.ProjectScaffoldReport(status="FAIL", directory="projects/new-board")
