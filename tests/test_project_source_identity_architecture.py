"""Guard the shared owner for current project-source identity capture."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.project_source_identity import (
    ProjectSourceRelation,
    current_project_source_identity,
    project_source_relation,
)
from kicad_tooling.hwrepo.source_state_models import CurrentProjectSourceIdentity

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

_ROOT = Path(__file__).parents[1]


def test_current_project_source_identity_has_a_shared_capability_owner() -> None:
    package = _ROOT / "kicad_tooling/hwrepo"
    owner = package / "project_source_identity.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.as_posix())
    expected_imports = {
        "project_configuration_sources": "capture_project_configuration_by_id",
        "project_source_hashes": "hash_project_sources",
        "source_state_models": "CurrentProjectSourceIdentity",
    }
    for module, name in expected_imports.items():
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == module
            and any(alias.name == name for alias in node.names)
            for node in tree.body
        ), f"project_source_identity.py must import {name} from {module}"
    assert (
        get_type_hints(current_project_source_identity, include_extras=True)["return"]
        == CurrentProjectSourceIdentity
    )

    consumers = (
        "verification_history.py",
        "verification_history_freshness.py",
        "verification_timeline.py",
        "review_handoff.py",
        "supplier_analysis_inputs.py",
    )
    for filename in consumers:
        consumer = ast.parse(
            (package / filename).read_text(encoding="utf-8"),
            filename=filename,
        )
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "project_source_identity"
            and any(alias.name == "current_project_source_identity" for alias in node.names)
            for node in consumer.body
        ), f"{filename} must use the shared source-identity owner"

    history_evidence = ast.parse(
        (package / "verification_history_evidence.py").read_text(encoding="utf-8")
    )
    assert not any(
        isinstance(node, ast.FunctionDef) and node.name == "current_source"
        for node in history_evidence.body
    )


def test_history_and_handoff_share_source_relation_semantics() -> None:
    current = CurrentProjectSourceIdentity(
        source_hashes={"examples/projects/controller/board.kicad_pcb": "a" * 64},
        project_manifest_sha256="b" * 64,
    )
    assert (
        project_source_relation(
            current.source_hashes,
            current.project_manifest_sha256,
            current,
        )
        == "CURRENT"
    )
    assert (
        project_source_relation(
            current.source_hashes,
            "c" * 64,
            current,
        )
        == "HISTORICAL"
    )
    assert project_source_relation({}, current.project_manifest_sha256, current) == "UNKNOWN"
    assert get_type_hints(project_source_relation, include_extras=True)["return"] == (
        ProjectSourceRelation
    )

    package = _ROOT / "kicad_tooling/hwrepo"
    for filename in ("verification_history_evidence.py", "review_handoff_models.py"):
        tree = ast.parse((package / filename).read_text(encoding="utf-8"), filename=filename)
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "project_source_identity"
            and any(alias.name == "project_source_relation" for alias in node.names)
            for node in tree.body
        ), f"{filename} must use the shared project-source relation owner"
