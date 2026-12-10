"""Guard release report model ownership and compatibility exports."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import (
    models,
    release_export_contract,
    release_model_types,
    release_package_models,
    release_report_models,
)
from kicad_tooling.hwrepo.policy_issue_models import PolicyIssue
from kicad_tooling.hwrepo.source_state_models import SourceState

pytestmark = pytest.mark.architecture

_REPOSITORY_ROOT = Path(__file__).parents[1]
_RELEASE_TYPE_NAMES = frozenset({"ReleaseClass"})
_RELEASE_REPORT_NAMES = frozenset(
    {"ReleaseExportReport", "ReleaseReadinessReport", "ScopedReleasePortableReport"}
)
_RELEASE_PACKAGE_NAMES = frozenset({"ReleasePackageIndex", "ReleasePackageReport"})
_SCHEMA_SHA256 = {
    "ReleaseExportReport": "100a9061110aaad8780c6ce90021e7b5ced82212984fd7753a7610e273db7dbb",
    "ReleasePackageIndex": "798c5a50ece2169c74aa08b781176ed0e482fbc9bb96093b1db258e5a5cd3014",
    "ReleasePackageReport": "46522c123da0b9f693587fcf24fe0820425b9c4fad38013541da01779d05b10c",
    "ReleaseReadinessReport": "9df673fea0f7201d86043ad48d2eaf98f67fe4fbaf1105e7b57f4a89892bdaf8",
    "ScopedReleasePortableReport": "16638a1995afdc4b35316e8aa4dd2d354493a69fafcf8dab195e0e368f6339a5",
}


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
    export_contract_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_export_contract.py"
    package_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/release_package_models.py"

    assert len(type_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(report_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(export_contract_path.read_text(encoding="utf-8").splitlines()) < 500
    assert len(package_path.read_text(encoding="utf-8").splitlines()) < 500
    assert Path(release_export_contract.__file__).resolve() == export_contract_path.resolve()
    assert _owner_imports(type_path) == {"enum"}
    assert _owner_imports(report_path) == {
        "pydantic",
        "typing",
        "command_evidence_models",
        "model_primitives",
        "policy_issue_models",
        "project_configuration_identity_models",
        "project_models",
        "project_static_pipeline_models",
        "release_export_contract",
        "release_model_types",
        "source_state_models",
    }
    assert _owner_imports(export_contract_path) == {
        "collections.abc",
        "command_evidence_models",
        "project_models",
    }
    assert _owner_imports(package_path) == {
        "pydantic",
        "project_configuration_identity_models",
        "source_state_models",
        "typing",
        "model_primitives",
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
            misplaced = (
                _RELEASE_TYPE_NAMES | _RELEASE_REPORT_NAMES | _RELEASE_PACKAGE_NAMES
            ) & names
            if misplaced:
                violations.append(
                    f"{path.relative_to(_REPOSITORY_ROOT)}:{node.lineno}: {sorted(misplaced)}"
                )

    assert not violations, "Production imports must use release model owners: " + "; ".join(
        violations
    )


def test_models_registry_reexports_preserve_release_identity_and_json() -> None:
    assert models.ReleaseClass is release_model_types.ReleaseClass
    for name in _RELEASE_REPORT_NAMES:
        assert getattr(models, name) is getattr(release_report_models, name)
    for name in _RELEASE_PACKAGE_NAMES:
        assert getattr(models, name) is getattr(release_package_models, name)

    readiness = release_report_models.ReleaseReadinessReport(
        release_id="candidate-1",
        release_class=release_model_types.ReleaseClass.ENGINEERING_REVIEW,
        source=SourceState(commit="a" * 40, clean=True),
        status="FAIL",
        issues=(PolicyIssue(code="SOURCE", location="manifest", message="source changed"),),
    )
    package = release_package_models.ReleasePackageReport(
        status="PASS",
        source_commit="a" * 40,
        package="build/packages/release.zip",
        package_sha256="b" * 64,
        manifest="build/releases/candidate-1/manifest.json",
        restored_to="build/restores/candidate-1",
    )

    assert (
        models.ReleaseReadinessReport.model_validate_json(readiness.model_dump_json()) == readiness
    )
    assert models.ReleasePackageReport.model_validate_json(package.model_dump_json()) == package
    assert package.model_dump(mode="json")["restored_to"] == "build/restores/candidate-1"

    for name, expected in _SCHEMA_SHA256.items():
        owner = release_package_models if name in _RELEASE_PACKAGE_NAMES else release_report_models
        model = getattr(owner, name)
        schema = json.dumps(model.model_json_schema(), sort_keys=True, separators=(",", ":"))
        assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == expected
        assert getattr(models, name) is model


def test_release_readiness_status_matches_issues_after_report_restore() -> None:
    issue = PolicyIssue(code="SOURCE", location="manifest", message="source changed")
    report_type = release_report_models.ReleaseReadinessReport
    passed = report_type(
        release_id="candidate-1",
        release_class=release_model_types.ReleaseClass.ENGINEERING_REVIEW,
        source=SourceState(commit="a" * 40, clean=True),
        status="PASS",
        issues=(),
    )
    failed = report_type(
        release_id="candidate-1",
        release_class=release_model_types.ReleaseClass.ENGINEERING_REVIEW,
        source=SourceState(commit="b" * 40, clean=False),
        status="FAIL",
        issues=(issue,),
    )

    assert report_type.model_validate_json(passed.model_dump_json()) == passed
    assert report_type.model_validate_json(failed.model_dump_json()) == failed
    assert passed.schema_version == "2"
    assert passed.model_dump(mode="json")["source"]["commit"] == "a" * 40

    legacy = report_type(
        schema_version="1",
        release_id="candidate-legacy",
        release_class=release_model_types.ReleaseClass.ENGINEERING_REVIEW,
        status="PASS",
        issues=(),
    )
    assert report_type.model_validate_json(legacy.model_dump_json()).source is None

    source_less_v2 = passed.model_dump(mode="json")
    source_less_v2.pop("source")
    with pytest.raises(ValidationError, match="schema 2 requires the captured source"):
        report_type.model_validate_json(json.dumps(source_less_v2))

    with pytest.raises(ValidationError, match="PASS requires clean committed source"):
        report_type(
            release_id="candidate-dirty-pass",
            release_class=release_model_types.ReleaseClass.ENGINEERING_REVIEW,
            source=SourceState(commit="a" * 40, clean=False),
            status="PASS",
            issues=(),
        )

    pass_with_issue = passed.model_dump(mode="json")
    pass_with_issue["issues"] = [issue.model_dump(mode="json")]
    with pytest.raises(ValidationError, match="PASS cannot contain policy issues"):
        report_type.model_validate_json(json.dumps(pass_with_issue))

    fail_without_issue = failed.model_dump(mode="json")
    fail_without_issue["issues"] = []
    with pytest.raises(ValidationError, match="FAIL must contain a policy issue"):
        report_type.model_validate_json(json.dumps(fail_without_issue))

    registry_path = _REPOSITORY_ROOT / "kicad_tooling/hwrepo/models.py"
    registry_classes = {
        node.name
        for node in ast.parse(registry_path.read_text(encoding="utf-8")).body
        if isinstance(node, ast.ClassDef)
    }
    assert not (_RELEASE_REPORT_NAMES | _RELEASE_PACKAGE_NAMES) & registry_classes
