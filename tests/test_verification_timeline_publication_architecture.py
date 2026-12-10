"""Guard verification-timeline freshness ownership and staged publication."""

from __future__ import annotations

import ast
from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.source_bound_receipt_publication import StagedReceiptDirectory
from kicad_tooling.hwrepo.source_state_models import CurrentProjectSourceIdentity
from kicad_tooling.hwrepo.verification_history_models import HistoryReadiness, HistoryRelease
from kicad_tooling.hwrepo.verification_history_snapshot_models import SavedSnapshot
from kicad_tooling.hwrepo.verification_timeline import (
    VerificationTimelineFreshnessEvidence,
    _LoadedPoint,
)
from kicad_tooling.hwrepo.verification_timeline_models import TimelinePointSelection

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]
_SOURCE = _ROOT / "kicad_tooling/hwrepo/verification_timeline.py"


def test_timeline_freshness_owner_is_frozen_and_typed() -> None:
    assert is_dataclass(_LoadedPoint)
    assert _LoadedPoint.__dataclass_params__.frozen
    point_fields = get_type_hints(_LoadedPoint, include_extras=True)
    assert point_fields == {
        "selection": TimelinePointSelection,
        "snapshot": SavedSnapshot,
        "release": HistoryRelease,
        "readiness": HistoryReadiness,
    }
    assert {field.name for field in fields(_LoadedPoint)} == set(point_fields)

    assert is_dataclass(VerificationTimelineFreshnessEvidence)
    assert VerificationTimelineFreshnessEvidence.__dataclass_params__.frozen
    evidence_fields = get_type_hints(VerificationTimelineFreshnessEvidence, include_extras=True)
    assert evidence_fields == {
        "root": Path,
        "project_id": str,
        "source_identity": CurrentProjectSourceIdentity,
        "points": tuple[_LoadedPoint, ...],
        "output_directory": Path,
        "staging_directory": Path,
    }
    assert {field.name for field in fields(VerificationTimelineFreshnessEvidence)} == set(
        evidence_fields
    )
    assert get_type_hints(VerificationTimelineFreshnessEvidence.verify)["return"] is type(None)


def test_timeline_comparison_stages_and_reconstructs_its_receipt() -> None:
    lines = _SOURCE.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=_SOURCE.as_posix())
    assert len(lines) < 500
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "build_verification_timeline"
    )
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "VerificationTimelineFreshnessEvidence",
        "staged_source_bound_receipt_from_factory",
        "_timeline_report",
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
        "publication.staging_directory / 'timeline.json'"
    )
    assert any(
        isinstance(node, ast.Attribute) and node.attr == "staging_directory"
        for node in ast.walk(builder)
    )
    assert any(
        isinstance(node, ast.Attribute) and node.attr == "output_directory"
        for node in ast.walk(builder)
    )
    assert StagedReceiptDirectory.__dataclass_params__.frozen
