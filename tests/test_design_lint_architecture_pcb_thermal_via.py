"""Keep thermal-via lint models and predicates in focused PCB owners."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import get_args

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import models
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.pcb_thermal_via_models import (
    PcbThermalViaCoverageReport,
    PcbThermalViaMap,
    PcbThermalViaRequirement,
)
from kicad_tooling.hwrepo.project_models import (
    ComponentIdentity,
    IgnoredChecks,
    PcbOnlyValidationContract,
    ProjectConfig,
    ProjectKind,
)
from tests.pcb_thermal_via_support import thermal_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.catalog_lint,
    pytest.mark.pcb_lint,
    pytest.mark.architecture,
]

ROOT = Path(__file__).resolve().parents[1]
HWREPO = ROOT / "kicad_tooling/hwrepo"


def test_thermal_via_models_have_one_focused_pcb_owner() -> None:
    owner = HWREPO / "pcb_thermal_via_models.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.as_posix())
    definitions = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}

    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert {
        "PcbThermalViaRequirement",
        "PcbThermalViaMap",
    } == definitions
    records = HWREPO / "pcb_thermal_via_records.py"
    record_tree = ast.parse(records.read_text(encoding="utf-8"), filename=records.as_posix())
    assert {node.name for node in record_tree.body if isinstance(node, ast.ClassDef)} == {
        "PcbThermalViaObservation",
        "PcbThermalViaCoverageEntry",
        "PcbThermalViaCoverageReport",
        "ThermalPlaneContour",
    }
    assert DesignLintPolicy.model_fields["pcb_thermal_via_map"].annotation in {
        PcbThermalViaMap | None,
    }
    assert PcbThermalViaRequirement.__module__.endswith("pcb_thermal_via_models")


def test_thermal_via_policy_and_report_fields_import_from_the_pcb_owner() -> None:
    policy_source = (HWREPO / "design_lint_policy_models.py").read_text(encoding="utf-8")
    report_source = (HWREPO / "design_lint_report_models.py").read_text(encoding="utf-8")
    assert "from .pcb_thermal_via_models import PcbThermalViaMap" in policy_source
    assert "from .pcb_thermal_via_records import" in report_source
    assert "PcbThermalViaCoverageReport," in report_source
    annotation = DesignLintReport.model_fields["pcb_thermal_via_coverage"].annotation
    assert PcbThermalViaCoverageReport in {annotation, *get_args(annotation)}

    legacy_source = (HWREPO / "models.py").read_text(encoding="utf-8")
    legacy_tree = ast.parse(legacy_source, filename="models.py")
    assert not any(
        isinstance(node, ast.ClassDef) and node.name.startswith("PcbThermalVia")
        for node in legacy_tree.body
    )
    assert not hasattr(models, "PcbThermalViaMap")


def test_thermal_via_predicate_is_the_catalogued_pcb_rule_owner() -> None:
    from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog

    rule = next(item for item in rule_catalog().rules if item.rule_id == "pcb.thermal_via_coverage")
    owner = "kicad_tooling/hwrepo/pcb_thermal_via_coverage.py#evaluate_pcb_thermal_via_requirement"
    implementation = HWREPO / "pcb_thermal_via_coverage.py"
    tree = ast.parse(implementation.read_text(encoding="utf-8"), filename=implementation.as_posix())
    functions = {
        node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    assert len(implementation.read_text(encoding="utf-8").splitlines()) < 500
    assert rule.theme == "pcb"
    assert rule.implementation_owner == owner
    assert owner in rule.implementation_refs
    assert "evaluate_pcb_thermal_via_requirement" in functions
    assert (
        len((HWREPO / "design_lint_pcb_geometry_scan.py").read_text(encoding="utf-8").splitlines())
        < 500
    )
    for path in HWREPO.glob("*thermal_via*.py"):
        assert len(path.read_text(encoding="utf-8").splitlines()) < 500, path.name
    scan_owner = HWREPO / "design_lint_pcb_thermal_via_scan.py"
    assert len(scan_owner.read_text(encoding="utf-8").splitlines()) < 500


def test_project_contracts_restrict_thermal_via_maps_to_full_pcb_projects() -> None:
    with pytest.raises(ValidationError, match="PCB geometry maps require an authoritative PCB"):
        ProjectConfig(
            schema_version="1",
            kind=ProjectKind.PCB_ONLY,
            assurance_profile="development",
            not_for_manufacture=True,
            project_id="synthetic-pcb-only",
            component_identity=ComponentIdentity(required=False, part_ids=()),
            toolchain_id="kicad-10",
            kicad_version="10.0.5",
            image="example.invalid/kicad:10.0.5",
            project="projects/synthetic/board.kicad_pro",
            source_roots=("projects/synthetic",),
            required_inputs=(),
            validation=PcbOnlyValidationContract(
                kind=ProjectKind.PCB_ONLY,
                expected_ignored_checks=IgnoredChecks(erc=(), drc=()),
            ),
            design_lint=DesignLintPolicy(pcb_thermal_via_map=thermal_map()),
        )
