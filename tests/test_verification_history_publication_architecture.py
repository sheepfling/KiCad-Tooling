"""Guard typed verification-history freshness and staged report publication."""

from __future__ import annotations

import ast
import json
from dataclasses import is_dataclass
from pathlib import Path
from typing import Literal, TypedDict, get_type_hints

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import verification_history_evidence
from kicad_tooling.hwrepo.comparison_change import Change
from kicad_tooling.hwrepo.release_approval_presentation import render_release_approval_summary
from kicad_tooling.hwrepo.release_contract_models import (
    ReleaseApproval,
    ReleaseArtifactKind,
    ReleaseStatus,
)
from kicad_tooling.hwrepo.release_readiness_view_models import ReleaseReadinessViewReport
from kicad_tooling.hwrepo.source_state_models import CurrentProjectSourceIdentity
from kicad_tooling.hwrepo.verification_history_freshness import (
    VerificationHistoryFreshnessEvidence,
)
from kicad_tooling.hwrepo.verification_history_models import (
    HistoryArtifact,
    HistoryArtifactKind,
    HistoryReadiness,
    HistoryRelease,
    HistoryReleaseApprovalChange,
    HistoryReleaseStatus,
    VerificationHistoryReport,
)
from kicad_tooling.hwrepo.verification_history_snapshot_models import SavedSnapshot

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


class _HistoryArtifactInput(TypedDict):
    id: str
    path: str
    sha256: str
    integrity: Literal["CURRENT"]


_SOURCE = _ROOT / "kicad_tooling/hwrepo/verification_history.py"


def _function(tree: ast.Module, name: str) -> ast.FunctionDef:
    return next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name
    )


def test_release_approval_views_keep_authored_fields_typed_and_distinct() -> None:
    readiness_fields = get_type_hints(ReleaseReadinessViewReport, include_extras=True)
    assert readiness_fields["manifest_status"] == ReleaseStatus | None
    assert readiness_fields["approval"] == ReleaseApproval | None
    assert readiness_fields["approval_identity_authentication"] == Literal["NOT_PROVIDED"]

    history_fields = get_type_hints(VerificationHistoryReport, include_extras=True)
    assert history_fields["release_approval_change"] == HistoryReleaseApprovalChange | None
    assert history_fields["artifact_comparison_available"] == bool | None
    change_fields = get_type_hints(HistoryReleaseApprovalChange, include_extras=True)
    assert change_fields["before_approval"] == ReleaseApproval | None
    assert change_fields["after_approval"] == ReleaseApproval | None
    assert change_fields["status_change"] == Change | None
    assert change_fields["approval_change"] == Change | None
    assert change_fields["comparison_available"] == bool | None
    assert change_fields["identity_authentication"] == Literal["NOT_PROVIDED"]

    presentation_fields = get_type_hints(render_release_approval_summary, include_extras=True)
    assert presentation_fields["manifest_status"] == ReleaseStatus | HistoryReleaseStatus | None
    assert "Manifest-authored release status: candidate" in render_release_approval_summary(
        ReleaseStatus.CANDIDATE, None
    )
    assert "Manifest-authored release status: NOT_SELECTED" in render_release_approval_summary(
        "NOT_SELECTED", None
    )
    assert "Manifest-authored release status: MISSING" in render_release_approval_summary(
        "MISSING", None
    )
    assert "Manifest-authored release status: UNAVAILABLE" in render_release_approval_summary(
        "UNAVAILABLE", None
    )

    root = Path(__file__).parents[1]
    presentation = root / "kicad_tooling/hwrepo/release_approval_presentation.py"
    assert len(presentation.read_text(encoding="utf-8").splitlines()) < 500
    for owner in ("release_readiness_view.py", "verification_history_html.py"):
        source = (root / "kicad_tooling/hwrepo" / owner).read_text(encoding="utf-8")
        assert "render_release_approval_summary" in source


def test_history_artifact_kind_preserves_open_nonempty_source_vocabulary() -> None:
    fields = get_type_hints(HistoryArtifact, include_extras=True)
    assert fields["kind"] == HistoryArtifactKind
    evidence_source = _ROOT / "kicad_tooling/hwrepo/verification_history_evidence.py"
    evidence_tree = ast.parse(evidence_source.read_text(encoding="utf-8"))
    artifact_call = next(
        node
        for node in ast.walk(evidence_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "HistoryArtifact"
    )
    kind_value = next(keyword.value for keyword in artifact_call.keywords if keyword.arg == "kind")
    assert ast.unparse(kind_value) == "item.kind.value"

    base: _HistoryArtifactInput = {
        "id": "release-file",
        "path": "build/release/bom.csv",
        "sha256": "0" * 64,
        "integrity": "CURRENT",
    }
    for kind in ReleaseArtifactKind:
        artifact = HistoryArtifact(kind=kind.value, **base)
        saved = artifact.model_dump(mode="json")
        assert saved["kind"] == kind.value
        assert HistoryArtifact.model_validate_json(artifact.model_dump_json()).kind == kind.value

    future_kind = "vendor_extension:analysis_evidence"
    future_artifact = HistoryArtifact.model_validate_json(json.dumps({**base, "kind": future_kind}))
    assert future_artifact.kind == future_kind
    assert json.loads(future_artifact.model_dump_json())["kind"] == future_kind
    with pytest.raises(ValidationError):
        HistoryArtifact(kind="", **base)


def test_history_owns_typed_freshness_and_stages_both_report_files() -> None:
    freshness_source = _ROOT / "kicad_tooling/hwrepo/verification_history_freshness.py"
    assert len(freshness_source.read_text(encoding="utf-8").splitlines()) < 500
    lines = _SOURCE.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=_SOURCE.as_posix())
    assert len(lines) < 500

    assert is_dataclass(VerificationHistoryFreshnessEvidence)
    dataclass_params = vars(VerificationHistoryFreshnessEvidence).get("__dataclass_params__")
    assert dataclass_params is not None
    assert getattr(dataclass_params, "frozen", False) is True
    fields = get_type_hints(VerificationHistoryFreshnessEvidence, include_extras=True)
    assert set(fields) == {
        "root",
        "project_id",
        "baseline_path",
        "candidate_path",
        "baseline_release_path",
        "candidate_release_path",
        "baseline_readiness_path",
        "candidate_readiness_path",
        "source_identity",
        "baseline_snapshot",
        "candidate_snapshot",
        "baseline_release",
        "candidate_release",
        "baseline_readiness",
        "candidate_readiness",
    }
    assert fields["root"] is Path
    assert fields["project_id"] is str
    assert fields["baseline_path"] is Path
    assert fields["candidate_path"] is Path
    assert fields["baseline_release_path"] == Path | None
    assert fields["candidate_release_path"] == Path | None
    assert fields["baseline_readiness_path"] == Path | None
    assert fields["candidate_readiness_path"] == Path | None
    assert fields["source_identity"] is CurrentProjectSourceIdentity
    assert fields["baseline_snapshot"] is SavedSnapshot
    assert fields["candidate_snapshot"] is SavedSnapshot
    assert fields["baseline_release"] is HistoryRelease
    assert fields["candidate_release"] is HistoryRelease
    assert fields["baseline_readiness"] is HistoryReadiness
    assert fields["candidate_readiness"] is HistoryReadiness
    assert get_type_hints(VerificationHistoryFreshnessEvidence.verify)["return"] is type(None)

    assert SavedSnapshot.__module__ == ("kicad_tooling.hwrepo.verification_history_snapshot_models")
    assert verification_history_evidence.SavedSnapshot is SavedSnapshot
    for module_name in (
        "verification_history_changes.py",
        "verification_history_freshness.py",
        "verification_history_readiness.py",
        "verification_history_stages.py",
        "verification_timeline.py",
        "review_handoff.py",
    ):
        source = (_ROOT / "kicad_tooling/hwrepo" / module_name).read_text(encoding="utf-8")
        consumer_tree = ast.parse(source, filename=module_name)
        owner_imports = [
            alias
            for node in ast.walk(consumer_tree)
            if isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "verification_history_snapshot_models"
            for alias in node.names
            if alias.name == "SavedSnapshot"
        ]
        compatibility_imports = [
            alias
            for node in ast.walk(consumer_tree)
            if isinstance(node, ast.ImportFrom)
            and node.level == 1
            and node.module == "verification_history_evidence"
            for alias in node.names
            if alias.name == "SavedSnapshot"
        ]
        assert owner_imports
        assert not compatibility_imports

    builder = _function(tree, "compare_verification_history")
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "VerificationHistoryFreshnessEvidence",
        "staged_source_bound_receipt",
        "verify",
        "write_model",
    } <= calls

    html_writes = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "write_text"
    ]
    assert len(html_writes) == 1
    html_write_function = html_writes[0].func
    assert isinstance(html_write_function, ast.Attribute)
    assert isinstance(html_write_function.value, ast.Name)
    assert html_write_function.value.id == "html_path"
    report_writes = [
        node
        for node in ast.walk(builder)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "write_model"
    ]
    assert len(report_writes) == 1
    assert ast.unparse(report_writes[0].args[0]) == (
        "publication.staging_directory / 'history.json'"
    )
