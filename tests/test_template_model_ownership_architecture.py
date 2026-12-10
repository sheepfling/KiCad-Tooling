"""Guard template lifecycle model ownership and serialized contracts."""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import models, template_models

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_MODEL_NAMES = (
    "TemplateContract",
    "TemplateUpgrade",
    "TemplateUpgradesCatalog",
    "TemplateAdoptionRecord",
    "TemplateInitReport",
    "TemplateAdoptReport",
    "TemplatePreflightReport",
    "TemplateBootstrapReport",
    "TemplateUpgradePlan",
    "CheckMetric",
    "DeviationMetrics",
    "TemplateMetricsReport",
)
_SCHEMA_SHA256 = {
    "TemplateContract": "f8f093e5593c81abab154bff3504ed06670eea18c06e975aab15b15137bc95f7",
    "TemplateUpgrade": "a961b4bde1bdd4c8ab5c0663ed2e8d5f0116383823943963c048ce957b2ed231",
    "TemplateUpgradesCatalog": "cffbd1e25e8c1fa92caf4bbfd9608675c1669ed84731acdc812e30cefcaae3f5",
    "TemplateAdoptionRecord": "ae9a11ddcfc70702531fe167d7c763fce425c6f3c3c7f30a9263050747529428",
    "TemplateInitReport": "a801b0d89d0847106c029dddc181de308a42cee74700f48c74b2396eb835d2bc",
    "TemplateAdoptReport": "e391326967241ab7b265d77e3a5c38a8e7bf08109e33b17b51df3de471c80bca",
    "TemplatePreflightReport": "e40cdaf50a2c1dea07e0f31d3e5cbc63b05566d1fe5fa1d3a73db76db9d5670e",
    "TemplateBootstrapReport": "3f6640e0f50ca72400d4e058a0fc0f5ff3020d696ce823f7dd6b2a0b0df51689",
    "TemplateUpgradePlan": "389f04a057297176612f4bd2013b4d4cb12455c1b8bfcb7d0fb4713d37ce8e54",
    "CheckMetric": "b2651376e52acb5424cbfc3462c284268e40cc2d07127022a506935bdafa66c4",
    "DeviationMetrics": "275ef825bfe522dbb007d741c471167462dd72ae6f5e2e44e95fc79272606578",
    "TemplateMetricsReport": "6d5c47dd8b4a630ed23f21608a1770640a8bc106b113438f38f951d7faa77bd0",
}


def _import_modules(path: Path) -> set[str]:
    return {
        node.module
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }


def test_template_model_owner_has_narrow_dependencies_and_reviewable_size() -> None:
    owner = _ROOT / "kicad_tooling/hwrepo/template_models.py"

    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert _import_modules(owner) == {
        "pydantic",
        "typing",
        "model_primitives",
        "policy_issue_models",
    }


def test_production_modules_import_template_models_from_the_owner() -> None:
    tooling = _ROOT / "kicad_tooling"
    registry = tooling / "hwrepo/models.py"
    misplaced_names = set(_MODEL_NAMES)
    violations: list[str] = []

    for path in tooling.rglob("*.py"):
        if path == registry:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module not in {
                "models",
                "hwrepo.models",
                "kicad_tooling.hwrepo.models",
            }:
                continue
            imported = misplaced_names.intersection(alias.name for alias in node.names)
            if imported:
                violations.append(f"{path.relative_to(_ROOT)}:{node.lineno}: {sorted(imported)}")

    assert not violations, "Import template lifecycle models from their owner: " + "; ".join(
        violations
    )


def test_registry_identity_and_pre_move_schema_hashes_are_preserved() -> None:
    for name in _MODEL_NAMES:
        owner_model = getattr(template_models, name)
        assert getattr(models, name) is owner_model
        schema = json.dumps(owner_model.model_json_schema(), sort_keys=True, separators=(",", ":"))
        assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _SCHEMA_SHA256[name]

    contract = template_models.TemplateContract(
        template_version="0.5.0",
        required_paths=("README.md",),
        adoption_guide="docs/ADOPTION.md",
        upgrades_catalog="templates/upgrades.json",
    )
    assert models.TemplateContract.model_validate_json(contract.model_dump_json()) == contract

    report = template_models.TemplateAdoptReport(
        project_id="demo",
        preflight="PASS",
        initialization="NOT_RUN",
        portable="NOT_RUN",
        status="FAIL",
    )
    restored = models.TemplateAdoptReport.model_validate_json(report.model_dump_json())
    assert restored == report
    assert restored.build_authorized is False
