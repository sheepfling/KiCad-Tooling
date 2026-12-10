"""Guard physical-voltage freshness ownership and staged receipt publication."""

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
from kicad_tooling.hwrepo.physical_voltage import (
    PhysicalVoltageFreshnessEvidence,
    VoltageInputs,
)
from kicad_tooling.hwrepo.physical_voltage_models import (
    PhysicalVoltageReviewReport,
    VoltageCapture,
    VoltageRequirement,
)
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def test_voltage_inputs_keep_capture_and_requirement_sources_typed() -> None:
    fields = get_type_hints(VoltageInputs, include_extras=True)
    assert fields["capture_source"] == ProjectModelCapture[VoltageCapture]
    assert fields["requirement_source"] == OptionalProjectModelRead[VoltageRequirement]


def test_physical_voltage_artifact_map_is_frozen_and_keeps_json_shape() -> None:
    artifact_path = RepositoryPath("index.html")
    artifact_hashes = {artifact_path: Digest("a" * 64)}
    report = PhysicalVoltageReviewReport(
        schema_version="1",
        status="PASS",
        project_id="controller",
        measured_receipt=RepositoryPath("build/measured-series/run/measured-series.json"),
        measured_receipt_sha256=Digest("b" * 64),
        capture_path=RepositoryPath("projects/controller/docs/voltage-capture.json"),
        capture_sha256=Digest("c" * 64),
        requirement_state="NOT_SELECTED",
        capture=VoltageCapture(
            project_id="controller",
            test_id="startup",
            source_csv=RepositoryPath("projects/controller/docs/voltage.csv"),
            source_sha256=Digest("d" * 64),
            channel="vout",
            unit="V",
            conditions={"load": "100 mA"},
            captured_at="2026-12-05T00:00:00Z",
            instrument="Synthetic scope",
        ),
        source_current=True,
        source_sha256=Digest("d" * 64),
        output_directory="build/physical-voltage/review",
        artifacts_sha256=artifact_hashes,
    )

    artifact_hashes.clear()

    assert (
        get_type_hints(PhysicalVoltageReviewReport, include_extras=True)["artifacts_sha256"]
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
    assert PhysicalVoltageReviewReport.model_validate_json(report.model_dump_json()) == report


def test_physical_voltage_freshness_owner_is_frozen_and_typed() -> None:
    assert is_dataclass(PhysicalVoltageFreshnessEvidence)
    assert PhysicalVoltageFreshnessEvidence.__dataclass_params__.frozen
    fields = get_type_hints(PhysicalVoltageFreshnessEvidence, include_extras=True)
    assert fields == {
        "root": Path,
        "project_id": str,
        "measured_receipt": Path,
        "capture_file": Path,
        "requirement_file": Path | None,
        "inputs": VoltageInputs,
    }
    assert get_type_hints(PhysicalVoltageFreshnessEvidence.verify)["return"] is type(None)


def test_physical_voltage_stages_and_rechecks_the_saved_receipt() -> None:
    source = _ROOT / "kicad_tooling/hwrepo/physical_voltage.py"
    lines = source.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=source.as_posix())
    assert len(lines) < 500
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "build_physical_voltage_review"
    )
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "PhysicalVoltageFreshnessEvidence",
        "staged_source_bound_receipt",
        "freeze_path_digest_inventory",
        "verify",
        "write_model",
    } <= calls
    assert "receipt_directory" not in calls

    report_writes = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "write_model"
    ]
    assert len(report_writes) == 1
    assert ast.unparse(report_writes[0].args[0]) == (
        "publication.staging_directory / 'physical-voltage.json'"
    )
