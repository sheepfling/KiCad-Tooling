"""Guard measured-comparison evidence ownership and atomic publication."""

from __future__ import annotations

import ast
from collections.abc import MutableMapping
from dataclasses import fields, is_dataclass
from decimal import Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Literal, cast, get_type_hints

import pytest

from kicad_tooling.hwrepo.measured_comparison_evidence import (
    MeasuredComparisonFreshnessEvidence,
    MeasuredRun,
)
from kicad_tooling.hwrepo.measured_comparison_models import (
    MeasuredComparisonReport,
    MeasuredRunIdentity,
)
from kicad_tooling.hwrepo.measured_series_models import MeasuredSeriesReport
from kicad_tooling.hwrepo.measured_source_freshness_models import (
    MeasuredSourceFreshnessStatus,
)
from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.physical_voltage import VoltageInputs

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def test_measured_comparison_capture_owner_is_frozen_and_typed() -> None:
    assert is_dataclass(MeasuredRun)
    assert MeasuredRun.__dataclass_params__.frozen
    run_hints = get_type_hints(MeasuredRun, include_extras=True)
    assert run_hints == {
        "path": Path,
        "report": MeasuredSeriesReport,
        "identity": MeasuredRunIdentity,
        "source_bytes": bytes,
        "times": tuple[Decimal, ...],
        "values": tuple[Decimal, ...],
    }
    assert {field.name for field in fields(MeasuredRun)} == set(run_hints)

    assert is_dataclass(MeasuredComparisonFreshnessEvidence)
    assert MeasuredComparisonFreshnessEvidence.__dataclass_params__.frozen
    evidence_hints = get_type_hints(MeasuredComparisonFreshnessEvidence, include_extras=True)
    assert evidence_hints["root"] is Path
    assert evidence_hints["baseline"] is MeasuredRun
    assert evidence_hints["candidate"] is MeasuredRun
    assert evidence_hints["alignment"] == Literal["absolute", "elapsed"]
    assert evidence_hints["interpolation_policy"] == Literal["linear"] | None
    assert evidence_hints["voltage_inputs"] == tuple[VoltageInputs, VoltageInputs] | None
    assert evidence_hints["output_directory"] is Path
    assert evidence_hints["staging_directory"] is Path
    assert {field.name for field in fields(MeasuredComparisonFreshnessEvidence)} == set(
        evidence_hints
    )


def test_measured_comparison_artifact_hashes_are_frozen_and_keep_json_shape() -> None:
    artifact_path = RepositoryPath("baseline-source.csv")
    artifact_hashes = {artifact_path: Digest("a" * 64)}

    def run_identity(
        receipt: str, source: str, report_hash: str, source_hash: str
    ) -> MeasuredRunIdentity:
        return MeasuredRunIdentity(
            receipt=RepositoryPath(receipt),
            receipt_sha256=Digest(report_hash),
            source=RepositoryPath(source),
            source_sha256=Digest(source_hash),
            source_state=MeasuredSourceFreshnessStatus.CURRENT,
            channel="voltage",
            unit="V",
            samples=2,
            first_time_seconds="0",
            last_time_seconds="1",
        )

    report = MeasuredComparisonReport(
        schema_version="1",
        project_id="controller",
        alignment="absolute",
        channel="voltage",
        unit="V",
        baseline=run_identity(
            "build/measured-series/baseline/measured-series.json",
            "projects/controller/docs/baseline.csv",
            "b" * 64,
            "c" * 64,
        ),
        candidate=run_identity(
            "build/measured-series/candidate/measured-series.json",
            "projects/controller/docs/candidate.csv",
            "d" * 64,
            "e" * 64,
        ),
        source_status="CURRENT",
        overlap="OVERLAP",
        display_points_baseline=2,
        display_points_candidate=2,
        output_directory="build/measured-comparison/controller-review",
        artifacts_sha256=artifact_hashes,
    )

    artifact_hashes.clear()

    assert dict(report.artifacts_sha256) == {artifact_path: Digest("a" * 64)}
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    with pytest.raises(TypeError):
        cast(MutableMapping[RepositoryPath, Digest], report.artifacts_sha256)[artifact_path] = (
            Digest("f" * 64)
        )

    serialized = report.model_dump(mode="json")
    assert serialized["artifacts_sha256"] == {str(artifact_path): "a" * 64}
    assert MeasuredComparisonReport.model_validate_json(report.model_dump_json()) == report


def test_measured_comparison_uses_shared_source_bound_publication() -> None:
    service = _ROOT / "kicad_tooling/hwrepo/measured_comparison.py"
    evidence = _ROOT / "kicad_tooling/hwrepo/measured_comparison_evidence.py"
    service_lines = service.read_text(encoding="utf-8").splitlines()
    evidence_lines = evidence.read_text(encoding="utf-8").splitlines()
    service_tree = ast.parse("\n".join(service_lines), filename=service.as_posix())
    evidence_tree = ast.parse("\n".join(evidence_lines), filename=evidence.as_posix())
    assert len(service_lines) < 500
    assert len(evidence_lines) < 500

    builder = next(
        node
        for node in service_tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "compare_measured_series"
    )
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "read_measured_comparison_run",
        "measured_voltage_acceptance",
        "staged_source_bound_receipt_from_factory",
        "write_model",
        "freeze_path_digest_inventory",
    } <= calls
    assert "receipt_directory" not in calls
    assert any(
        isinstance(node, ast.Attribute) and node.attr == "staging_directory"
        for node in ast.walk(builder)
    )
    assert any(
        isinstance(node, ast.Attribute) and node.attr == "output_directory"
        for node in ast.walk(builder)
    )

    evidence_owners = {
        node.name
        for node in evidence_tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert {"read_measured_comparison_run", "measured_voltage_acceptance"} <= evidence_owners
    evidence_calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(evidence_tree)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert "freeze_path_digest_inventory" in evidence_calls
