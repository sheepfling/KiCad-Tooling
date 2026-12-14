"""Guard release report model ownership and compatibility exports."""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import (
    models,
    release_model_types,
    release_report_models,
)
from kicad_tooling.hwrepo.policy_issue_models import PolicyIssue
from kicad_tooling.hwrepo.release_fabrication_copper_models import FabricationCopperReview
from kicad_tooling.hwrepo.release_fabrication_models import FabricationDrillFinding

pytestmark = [pytest.mark.architecture, pytest.mark.release_lint]

_REPOSITORY_ROOT = Path(__file__).parents[1]
_IPC_D356_VIA_SPANS_TEST = _REPOSITORY_ROOT / "tests/test_release_ipcd356_via_spans.py"
_RELEASE_TYPE_NAMES = frozenset({"ReleaseClass"})
_RELEASE_REPORT_NAMES = frozenset(
    {"ReleaseExportReport", "ReleasePackageReport", "ReleaseReadinessReport"}
)


def _owner_imports(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_release_model_owners_are_small_and_have_closed_dependencies() -> None:
    type_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_model_types.py"
    report_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_report_models.py"
    fabrication_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_models.py"
    review_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_drill_review.py"
    copper_geometry_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_geometry.py"
    )
    copper_apertures_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_apertures.py"
    )
    copper_roundrects_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_roundrects.py"
    )
    copper_obrounds_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_obrounds.py"
    )
    copper_aperture_macros_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_aperture_macros.py"
    )
    copper_identity_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_identity.py"
    )
    copper_region_arcs_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_region_arcs.py"
    )
    copper_region_capture_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_region_capture.py"
    )
    copper_region_uncertainty_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_region_uncertainty.py"
    )
    copper_regions_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_regions.py"
    )
    copper_models_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_models.py"
    )
    copper_review_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_review.py"
    )
    copper_scope_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_fabrication_copper_scope.py"
    )
    fabrication_capture_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/fabrication_evidence_capture.py"
    )
    fabrication_pipeline_path = (
        _REPOSITORY_ROOT / "kicad_tooling/hwrepo/fabrication_review_pipeline.py"
    )
    ipcd356_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_ipcd356.py"

    assert len(_IPC_D356_VIA_SPANS_TEST.read_text(encoding="utf-8").splitlines()) < 500

    assert len(type_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(report_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(fabrication_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(review_path.read_text(encoding="utf-8").splitlines()) < 500
    for path in (
        copper_geometry_path,
        copper_apertures_path,
        copper_roundrects_path,
        copper_obrounds_path,
        copper_aperture_macros_path,
        copper_identity_path,
        copper_region_arcs_path,
        copper_region_capture_path,
        copper_region_uncertainty_path,
        copper_regions_path,
        copper_models_path,
        copper_review_path,
        copper_scope_path,
        fabrication_capture_path,
        fabrication_pipeline_path,
        ipcd356_path,
    ):
        assert len(path.read_text(encoding="utf-8").splitlines()) < 500
    assert _owner_imports(type_path) == {"enum"}
    assert _owner_imports(report_path) == {
        "collections.abc",
        "typing",
        "model_primitives",
        "policy_issue_models",
        "command_evidence_models",
        "project_models",
        "release_fabrication_copper_models",
        "release_fabrication_models",
        "release_model_types",
        "source_state_models",
    }
    assert _owner_imports(fabrication_path) == {"typing", "pydantic", "model_primitives"}
    assert _owner_imports(copper_models_path) == {"typing", "pydantic", "model_primitives"}
    assert _owner_imports(ipcd356_path) == {"dataclasses", "pathlib", "typing"}
    assert _owner_imports(fabrication_capture_path) == {
        "collections.abc",
        "dataclasses",
        "pathlib",
        "artifact_access",
        "evidence",
    }
    assert _owner_imports(fabrication_pipeline_path) == {
        "dataclasses",
        "pathlib",
        "typing",
        "fabrication_evidence_capture",
        "project_models",
        "release_fabrication_copper_models",
        "release_fabrication_copper_review",
        "release_fabrication_drill_review",
        "release_fabrication_models",
        "release_report_models",
    }
    assert _owner_imports(copper_geometry_path) == {
        "dataclasses",
        "pathlib",
        "typing",
        "release_fabrication_copper_regions",
        "release_fabrication_copper_arcs",
        "release_fabrication_copper_apertures",
        "release_fabrication_copper_identity",
        "release_fabrication_copper_region_arcs",
        "release_fabrication_copper_region_capture",
        "release_fabrication_copper_aperture_macros",
        "release_ipcd356",
    }
    assert _owner_imports(copper_apertures_path) == {
        "collections.abc",
        "dataclasses",
        "decimal",
        "pathlib",
        "typing",
        "release_fabrication_copper_regions",
        "release_fabrication_copper_roundrects",
        "release_fabrication_copper_obrounds",
    }
    assert _owner_imports(copper_roundrects_path) == {
        "collections.abc",
        "pathlib",
        "release_fabrication_copper_arcs",
        "release_fabrication_copper_regions",
    }
    assert _owner_imports(copper_obrounds_path) == {
        "math",
        "pathlib",
        "release_fabrication_copper_arcs",
        "release_fabrication_copper_regions",
    }
    assert _owner_imports(copper_aperture_macros_path) == {
        "collections.abc",
        "pathlib",
        "release_fabrication_copper_regions",
    }
    assert _owner_imports(copper_identity_path) == {
        "dataclasses",
        "pathlib",
        "release_fabrication_copper_regions",
    }
    assert _owner_imports(copper_region_arcs_path) == {
        "collections.abc",
        "itertools",
        "pathlib",
        "typing",
        "release_fabrication_copper_arcs",
        "release_fabrication_copper_regions",
    }
    assert _owner_imports(copper_region_capture_path) == {
        "collections.abc",
        "pathlib",
        "release_fabrication_copper_regions",
    }
    assert _owner_imports(copper_region_uncertainty_path) == {"collections.abc"}
    assert _owner_imports(copper_regions_path) == {
        "collections",
        "collections.abc",
        "dataclasses",
        "pathlib",
        "typing",
        "release_fabrication_copper_region_uncertainty",
    }
    assert _owner_imports(copper_review_path) == {
        "collections",
        "collections.abc",
        "fabrication_evidence_capture",
        "pathlib",
        "typing",
        "release_fabrication_copper_geometry",
        "release_fabrication_copper_identity",
        "release_fabrication_copper_models",
        "release_fabrication_copper_scope",
        "release_ipcd356",
    }
    assert _owner_imports(copper_scope_path) == {
        "collections.abc",
        "typing",
        "release_fabrication_copper_models",
        "release_fabrication_copper_regions",
    }
    review_tree = ast.parse(review_path.read_text(encoding="utf-8"))
    assert {
        alias.name
        for node in ast.walk(review_tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } == {"re"}
    assert _owner_imports(review_path) == {
        "collections.abc",
        "decimal",
        "fabrication_evidence_capture",
        "pathlib",
        "typing",
        "release_ipcd356",
        "release_fabrication_models",
    }


def test_production_modules_import_release_models_from_their_owners() -> None:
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
            names = {alias.name for alias in node.names}
            misplaced = (_RELEASE_TYPE_NAMES | _RELEASE_REPORT_NAMES) & names
            if misplaced:
                violations.append(
                    f"{path.relative_to(_REPOSITORY_ROOT)}:{node.lineno}: {sorted(misplaced)}"
                )

    assert not violations, "Production imports must use release model owners: " + "; ".join(
        violations
    )


def test_models_registry_reexports_preserve_release_identity_and_json() -> None:
    assert models.ReleaseClass is release_model_types.ReleaseClass
    assert models.ReleaseExportReport is release_report_models.ReleaseExportReport
    assert models.ReleasePackageReport is release_report_models.ReleasePackageReport
    assert models.ReleaseReadinessReport is release_report_models.ReleaseReadinessReport
    assert models.FabricationCopperReview is FabricationCopperReview
    copper_review = FabricationCopperReview(
        status="REVIEW",
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        findings=(
            models.FabricationCopperFinding(
                code="UNSUPPORTED_EVIDENCE",
                location="fabrication outputs",
                message="Synthetic geometry is outside the supported profile.",
            ),
        ),
    )
    assert (
        models.FabricationCopperReview.model_validate_json(copper_review.model_dump_json())
        == copper_review
    )
    legacy_copper_payload = copper_review.model_dump(mode="json")
    legacy_copper_payload["scope"] = "positive_x2_circular_primitives"
    legacy_copper_payload.pop("region_count")
    legacy_copper_review = FabricationCopperReview.model_validate_json(
        json.dumps(legacy_copper_payload)
    )
    assert legacy_copper_review.scope == "positive_x2_circular_primitives"
    assert legacy_copper_review.region_count == 0

    readiness = release_report_models.ReleaseReadinessReport(
        release_id="candidate-1",
        release_class=release_model_types.ReleaseClass.ENGINEERING_REVIEW,
        status="FAIL",
        issues=(PolicyIssue(code="SOURCE", location="manifest", message="source changed"),),
        review_candidates=(
            PolicyIssue(
                code="FABRICATION_DRILL_REVIEW",
                location="board-1",
                message="Review plated and unplated drill locations: MISSING_PLATED_DRILL (10,-5) mm",
            ),
        ),
    )
    package = release_report_models.ReleasePackageReport(
        status="PASS",
        source_commit="a" * 40,
        package="build/packages/release.zip",
        package_sha256="b" * 64,
        manifest="build/releases/candidate-1/manifest.json",
    )

    assert (
        models.ReleaseReadinessReport.model_validate_json(readiness.model_dump_json()) == readiness
    )
    assert models.ReleasePackageReport.model_validate_json(package.model_dump_json()) == package


def test_drill_size_mismatch_requires_complete_typed_evidence() -> None:
    finding = FabricationDrillFinding(
        code="DRILL_SIZE_MISMATCH",
        location="(9.999980, -5.001260) mm",
        message="The IPC and Excellon tool diameters differ.",
        d356_drill_diameter_nm=299_720,
        excellon_tool_diameter_nm=302_000,
        diameter_tolerance_nm=1_770,
    )
    restored = FabricationDrillFinding.model_validate_json(finding.model_dump_json())

    assert restored == finding
    with pytest.raises(ValidationError, match="needs both diameters"):
        FabricationDrillFinding(
            code="DRILL_SIZE_MISMATCH",
            location="(0, 0) mm",
            message="incomplete comparison",
            d356_drill_diameter_nm=299_720,
        )
    with pytest.raises(ValidationError, match="Only drill-size findings"):
        FabricationDrillFinding(
            code="MISSING_PLATED_DRILL",
            location="(0, 0) mm",
            message="missing drill",
            d356_drill_diameter_nm=299_720,
        )
