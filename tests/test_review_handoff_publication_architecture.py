"""Architecture contracts for source-bound review-handoff publication."""

from __future__ import annotations

import ast
import inspect
from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.review_handoff import (
    ReviewHandoffFreshnessEvidence,
    export_review_handoff,
)

pytestmark = pytest.mark.architecture


def test_review_handoff_freshness_owner_is_typed_and_frozen() -> None:
    assert is_dataclass(ReviewHandoffFreshnessEvidence)
    parameters = getattr(ReviewHandoffFreshnessEvidence, "__dataclass_params__", None)
    assert parameters is not None and parameters.frozen
    annotations = get_type_hints(ReviewHandoffFreshnessEvidence)
    assert set(annotations) == {
        "root",
        "project_id",
        "baseline",
        "candidate",
        "notes",
        "inputs",
        "baseline_evidence",
        "candidate_evidence",
    }
    assert annotations["root"] is Path
    assert annotations["baseline"] is Path
    assert annotations["candidate"] is Path
    assert annotations["notes"] is Path
    assert {field.name for field in fields(ReviewHandoffFreshnessEvidence)} == set(annotations)
    assert get_type_hints(ReviewHandoffFreshnessEvidence.verify)["return"] is type(None)


def test_review_handoff_uses_shared_staged_source_bound_publication() -> None:
    tree = ast.parse(inspect.getsource(export_review_handoff))
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "ReviewHandoffFreshnessEvidence",
        "staged_source_bound_receipt",
        "verify",
        "write_model",
    } <= calls
    assert "receipt_directory" not in calls
