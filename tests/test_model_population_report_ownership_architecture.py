"""Guard the owner and retained source-map contract for model-population reports."""

from __future__ import annotations

import ast
import hashlib
import json
from operator import setitem
from pathlib import Path
from types import MappingProxyType
from typing import Any, cast

import pytest

from kicad_tooling.hwrepo import models, three_d_models

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_MODEL_SHA256 = "a" * 64
_MODEL_PATH = "projects/controller/kicad/models/header.step"
_REPORT_SCHEMA_SHA256 = "08a1f55791a520578e00f163663b95bca7485e83cd0efcd6a0501dd268dfdf30"
_REPORT_CONSUMERS = (
    "kicad_tooling/hwrepo/model_population.py",
    "kicad_tooling/hwrepo/model_population_plan.py",
    "kicad_tooling/hwrepo/model_population_receipt.py",
    "kicad_tooling/hwrepo/mcp_3d_tools.py",
    "kicad_tooling/hwrepo/mcp_3d_workflow.py",
    "kicad_tooling/hwrepo/mcp_planning.py",
)


def test_population_report_has_one_direct_contract_owner() -> None:
    owner = three_d_models.ModelPopulationReport
    assert owner.__module__.endswith("three_d_models")
    assert models.ModelPopulationReport is owner

    for relative in _REPORT_CONSUMERS:
        tree = ast.parse((_ROOT / relative).read_text(encoding="utf-8"))
        direct_owner_import = any(
            isinstance(node, ast.ImportFrom)
            and node.module == "three_d_models"
            and any(alias.name == "ModelPopulationReport" for alias in node.names)
            for node in ast.walk(tree)
        )
        assert direct_owner_import, f"{relative} must import the contract from three_d_models"


def test_population_report_freezes_model_hashes_and_preserves_json_schema() -> None:
    supplied = {_MODEL_PATH: _MODEL_SHA256}
    report = three_d_models.ModelPopulationReport(
        status="PLAN",
        project_id="controller",
        run_directory="build/diagnostics/model-population",
        model_sha256=supplied,
    )
    supplied[_MODEL_PATH] = "b" * 64

    assert isinstance(report.model_sha256, MappingProxyType)
    assert dict(report.model_sha256) == {_MODEL_PATH: _MODEL_SHA256}
    with pytest.raises(TypeError):
        setitem(cast(Any, report.model_sha256), _MODEL_PATH, "c" * 64)

    serialized = report.model_dump(mode="json")
    assert serialized["model_sha256"] == {_MODEL_PATH: _MODEL_SHA256}
    restored = three_d_models.ModelPopulationReport.model_validate_json(report.model_dump_json())
    assert restored == report
    assert restored.build_authorized is False
    assert restored.checks_required is True

    schema = json.dumps(
        three_d_models.ModelPopulationReport.model_json_schema(),
        sort_keys=True,
        separators=(",", ":"),
    )
    assert hashlib.sha256(schema.encode("utf-8")).hexdigest() == _REPORT_SCHEMA_SHA256
