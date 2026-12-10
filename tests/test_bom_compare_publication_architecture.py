"""Guard typed freshness evidence and atomic BOM comparison publication."""

from __future__ import annotations

import ast
from dataclasses import is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.bom_compare import BomComparisonFreshnessEvidence
from kicad_tooling.hwrepo.bom_compare_models import BomComparisonReport
from kicad_tooling.hwrepo.purchasing_models import PurchasingReport
from kicad_tooling.hwrepo.report_receipt_access import LoadedReportReceipt
from kicad_tooling.hwrepo.source_bound_receipt_publication import StagedReceiptDirectory

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def test_freshness_owner_is_frozen_and_retains_both_typed_receipts() -> None:
    assert is_dataclass(BomComparisonFreshnessEvidence)
    assert get_type_hints(BomComparisonFreshnessEvidence, include_extras=True) == {
        "root": Path,
        "project_id": str,
        "before": LoadedReportReceipt[PurchasingReport],
        "after": LoadedReportReceipt[PurchasingReport],
        "report": BomComparisonReport,
        "publication": StagedReceiptDirectory,
    }


def test_builder_stages_saved_receipts_without_requiring_current_source_hashes() -> None:
    source = _ROOT / "kicad_tooling/hwrepo/bom_compare.py"
    lines = source.read_text(encoding="utf-8").splitlines()
    tree = ast.parse("\n".join(lines), filename=source.as_posix())
    assert len(lines) < 500
    builder = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "compare_bom"
    )
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(builder)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "receipt_directory_path",
        "staged_source_bound_receipt_from_factory",
        "BomComparisonFreshnessEvidence",
        "model_json_bytes",
        "read_parts_receipt",
    } <= calls
    assert "receipt_directory" not in calls
    assert "hashes" not in calls

    evidence = next(
        node
        for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "BomComparisonFreshnessEvidence"
    )
    decorators = evidence.decorator_list
    assert any(
        isinstance(decorator, ast.Call)
        and isinstance(decorator.func, ast.Name)
        and decorator.func.id == "dataclass"
        and any(
            keyword.arg == "frozen"
            and isinstance(keyword.value, ast.Constant)
            and keyword.value.value is True
            for keyword in decorator.keywords
        )
        for decorator in decorators
    )
    verifier = next(
        node
        for node in evidence.body
        if isinstance(node, ast.FunctionDef) and node.name == "verify"
    )
    verified_calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(verifier)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {"read_parts_receipt", "_compare", "_html", "digest", "model_json_bytes"} <= (
        verified_calls
    )
    assert "hashes" not in verified_calls
