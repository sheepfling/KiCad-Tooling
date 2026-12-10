"""Ownership and typed handoffs for shared source freshness."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.project_source_hashes import compare_source_inventory_freshness
from kicad_tooling.hwrepo.source_state_models import (
    SourceHashComparisonMode,
    SourceInventoryFreshnessResult,
)
from kicad_tooling.hwrepo.supplier_analysis_inputs import SupplierAnalysisInputs

pytestmark = [pytest.mark.architecture, pytest.mark.evidence_lint]

_ROOT = Path(__file__).parents[1]
_PACKAGE = _ROOT / "kicad_tooling/hwrepo"
_CONSUMERS = (
    "cross_probe_admission.py",
    "review_overview_receipts.py",
    "supplier_analysis_inputs.py",
    "variant_parts_review.py",
    "variant_parts_review_evidence.py",
)


def test_shared_source_freshness_has_one_typed_owner() -> None:
    hints = get_type_hints(compare_source_inventory_freshness, include_extras=True)
    assert hints["mode"] is SourceHashComparisonMode
    assert hints["return"] is SourceInventoryFreshnessResult
    assert (
        get_type_hints(SupplierAnalysisInputs, include_extras=True)["source_freshness"]
        is SourceInventoryFreshnessResult
    )

    for filename in _CONSUMERS:
        tree = ast.parse((_PACKAGE / filename).read_text(encoding="utf-8"), filename=filename)
        assert any(
            isinstance(node, ast.ImportFrom)
            and node.module == "project_source_hashes"
            and any(alias.name == "compare_source_inventory_freshness" for alias in node.names)
            for node in tree.body
        ), f"{filename} must import the canonical source-freshness owner"
        assert not any(
            isinstance(node, ast.ImportFrom)
            and node.module == "review_overview_evidence"
            and any(alias.name == "source_mismatch" for alias in node.names)
            for node in tree.body
        ), f"{filename} must not depend on the overview compatibility adapter"


def test_overview_source_mismatch_is_only_a_compatibility_adapter() -> None:
    tree = ast.parse(
        (_PACKAGE / "review_overview_evidence.py").read_text(encoding="utf-8"),
        filename="review_overview_evidence.py",
    )
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "source_mismatch"
    )
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "compare_source_inventory_freshness"
        for node in ast.walk(function)
    )
