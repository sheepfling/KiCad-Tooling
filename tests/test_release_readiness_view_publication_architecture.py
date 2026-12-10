"""Architecture contracts for source-bound release-readiness publication."""

from __future__ import annotations

import ast
from dataclasses import is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.model_primitives import Digest, GitCommit
from kicad_tooling.hwrepo.release_contract_models import ReleaseManifest
from kicad_tooling.hwrepo.release_readiness_view import ReleaseReadinessFreshnessEvidence
from kicad_tooling.hwrepo.release_readiness_view_models import ReleaseDependencyInventory
from kicad_tooling.hwrepo.source_state_models import SourceHashInventory

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def test_freshness_owner_is_frozen_and_carries_typed_release_inputs() -> None:
    assert is_dataclass(ReleaseReadinessFreshnessEvidence)
    parameters = getattr(ReleaseReadinessFreshnessEvidence, "__dataclass_params__", None)
    assert parameters is not None and parameters.frozen
    fields = get_type_hints(ReleaseReadinessFreshnessEvidence, include_extras=True)
    assert set(fields) == {
        "root",
        "manifest_path",
        "manifest",
        "manifest_sha256",
        "source_commit",
        "source_stable",
        "source_hashes",
        "dependency_inventory",
    }
    assert fields["root"] is Path
    assert fields["manifest_path"] is Path
    assert fields["manifest"] is ReleaseManifest
    assert fields["manifest_sha256"] is Digest
    assert fields["source_commit"] is GitCommit
    assert fields["source_stable"] is bool
    assert fields["source_hashes"] == SourceHashInventory
    assert fields["dependency_inventory"] is ReleaseDependencyInventory
    assert get_type_hints(ReleaseReadinessFreshnessEvidence.verify)["return"] is type(None)


def test_release_readiness_view_stages_and_rechecks_saved_receipt() -> None:
    source = _ROOT / "kicad_tooling/hwrepo/release_readiness_view.py"
    lines = source.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=source.as_posix())
    assert len(lines) < 500
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "capture_release_readiness"
    )
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "ReleaseReadinessFreshnessEvidence",
        "staged_source_bound_receipt",
        "verify",
        "write_model",
    } <= calls
    assert "receipt_directory" not in calls
