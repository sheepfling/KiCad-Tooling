"""Guard thermal-review freshness ownership and staged receipt publication."""

from __future__ import annotations

import ast
from collections.abc import MutableMapping
from dataclasses import is_dataclass
from pathlib import Path
from types import MappingProxyType
from typing import cast, get_type_hints

import pytest

from kicad_tooling.hwrepo.measured_channel_evidence import (
    OptionalProjectModelRead,
    ProjectModelCapture,
)
from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.source_bound_receipt_publication import StagedReceiptDirectory
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory
from kicad_tooling.hwrepo.thermal_review import (
    ThermalInputs,
    ThermalReviewFreshnessEvidence,
)
from kicad_tooling.hwrepo.thermal_review_models import (
    TemperatureCapture,
    TemperatureRequirement,
    ThermalReviewReport,
)

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def test_thermal_inputs_keep_capture_and_requirement_sources_typed() -> None:
    fields = get_type_hints(ThermalInputs, include_extras=True)
    assert fields["capture_source"] == ProjectModelCapture[TemperatureCapture]
    assert fields["requirement_source"] == OptionalProjectModelRead[TemperatureRequirement]


def test_thermal_artifact_map_is_frozen_and_keeps_json_shape() -> None:
    artifact_path = RepositoryPath("index.html")
    artifact_hashes = {artifact_path: Digest("a" * 64)}
    report = ThermalReviewReport(
        schema_version="1",
        status="PASS",
        project_id="controller",
        measured_receipt=RepositoryPath("build/measured-series/run/measured-series.json"),
        measured_receipt_sha256=Digest("b" * 64),
        capture_path=RepositoryPath("projects/controller/docs/thermal-capture.json"),
        capture_sha256=Digest("c" * 64),
        requirement_state="NOT_SELECTED",
        capture=TemperatureCapture(
            project_id="controller",
            test_id="load",
            source_csv=RepositoryPath("projects/controller/docs/thermal.csv"),
            source_sha256=Digest("d" * 64),
            channel="temp_case",
            unit="degC",
            conditions={"load": "300 mA"},
            captured_at="2026-12-05T00:00:00Z",
            instrument="Synthetic thermocouple logger",
        ),
        source_current=True,
        source_sha256=Digest("d" * 64),
        output_directory="build/thermal-review/review",
        artifacts_sha256=artifact_hashes,
    )

    artifact_hashes.clear()

    assert (
        get_type_hints(ThermalReviewReport, include_extras=True)["artifacts_sha256"]
        == SerializedPathDigestInventory
    )
    assert dict(report.artifacts_sha256) == {artifact_path: Digest("a" * 64)}
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    with pytest.raises(TypeError):
        cast(MutableMapping[RepositoryPath, Digest], report.artifacts_sha256)[artifact_path] = (
            Digest("e" * 64)
        )

    serialized = report.model_dump(mode="json")
    assert serialized["artifacts_sha256"] == {str(artifact_path): "a" * 64}
    assert ThermalReviewReport.model_validate_json(report.model_dump_json()) == report


def test_thermal_review_freshness_owner_is_frozen_and_typed() -> None:
    assert is_dataclass(ThermalReviewFreshnessEvidence)
    assert ThermalReviewFreshnessEvidence.__dataclass_params__.frozen
    assert get_type_hints(ThermalReviewFreshnessEvidence, include_extras=True) == {
        "root": Path,
        "project_id": str,
        "measured_receipt": Path,
        "capture_file": Path,
        "requirement_file": Path | None,
        "inputs": ThermalInputs,
        "publication": StagedReceiptDirectory,
    }
    assert get_type_hints(ThermalReviewFreshnessEvidence.verify)["return"] is type(None)


def test_thermal_review_stages_and_verifies_its_complete_receipt() -> None:
    source = _ROOT / "kicad_tooling/hwrepo/thermal_review.py"
    lines = source.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=source.as_posix())
    assert len(lines) < 500
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "build_thermal_review"
    )
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "staged_source_bound_receipt_from_factory",
        "freeze_path_digest_inventory",
        "ThermalReviewFreshnessEvidence",
        "write_model",
    } <= calls
    assert "receipt_directory" not in calls

    freshness = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ThermalReviewFreshnessEvidence"
    )
    verifier = next(
        node
        for node in freshness.body
        if isinstance(node, ast.FunctionDef) and node.name == "verify"
    )
    verified_calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(verifier)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "load_thermal_inputs",
        "evaluate_thermal_inputs",
        "freeze_path_digest_inventory",
        "model_json_bytes",
    } <= verified_calls
