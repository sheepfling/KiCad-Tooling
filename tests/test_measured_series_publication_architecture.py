"""Guard measured-series freshness ownership and staged publication."""

from __future__ import annotations

import ast
from dataclasses import fields, is_dataclass
from pathlib import Path
from types import MappingProxyType
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.measured_series import MeasuredSeriesFreshnessEvidence
from kicad_tooling.hwrepo.measured_series_models import MeasuredSeriesReport
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def test_measured_series_freshness_owner_is_frozen_and_typed() -> None:
    assert is_dataclass(MeasuredSeriesFreshnessEvidence)
    assert MeasuredSeriesFreshnessEvidence.__dataclass_params__.frozen
    fields_by_name = get_type_hints(MeasuredSeriesFreshnessEvidence, include_extras=True)
    assert fields_by_name == {
        "root": Path,
        "project_id": str,
        "source_path": Path,
        "source": str,
        "source_bytes": bytes,
        "source_sha256": str,
        "output_directory": Path,
        "staging_directory": Path,
    }
    assert {field.name for field in fields(MeasuredSeriesFreshnessEvidence)} == set(fields_by_name)
    assert get_type_hints(MeasuredSeriesFreshnessEvidence.verify)["return"] is type(None)


def test_measured_series_import_stages_and_rechecks_its_report() -> None:
    source = _ROOT / "kicad_tooling/hwrepo/measured_series.py"
    lines = source.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=source.as_posix())
    assert len(lines) < 500
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "import_measured_series"
    )
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "MeasuredSeriesFreshnessEvidence",
        "staged_source_bound_receipt_from_factory",
        "write_model",
    } <= calls
    assert "receipt_directory" not in calls
    staged_destinations = [
        node.value
        for node in ast.walk(builder)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "destination" for target in node.targets
        )
    ]
    assert any(
        ast.unparse(value) == "publication.staging_directory" for value in staged_destinations
    )


def test_measured_series_report_freezes_artifact_inventory_and_keeps_json_shape() -> None:
    assert (
        get_type_hints(MeasuredSeriesReport, include_extras=True)["artifacts_sha256"]
        is SerializedPathDigestInventory
    )
    supplied = {"source.csv": "a" * 64}
    report = MeasuredSeriesReport(
        status="PASS",
        project_id="controller",
        source="docs/measurement.csv",
        source_sha256="b" * 64,
        time_column="time",
        time_unit="s",
        channels=({"column": "voltage", "unit": "V"},),
        samples=2,
        output_directory="build/measured-series/check",
        artifacts_sha256=supplied,
    )

    supplied.clear()
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    assert dict(report.artifacts_sha256) == {"source.csv": "a" * 64}
    with pytest.raises(TypeError):
        report.artifacts_sha256["plot.svg"] = "c" * 64  # type: ignore[index]

    assert report.model_dump(mode="json")["artifacts_sha256"] == {"source.csv": "a" * 64}
    assert MeasuredSeriesReport.model_validate_json(report.model_dump_json()) == report
