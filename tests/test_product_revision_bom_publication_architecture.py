"""Guard typed saved-view freshness and staged revision-BOM publication."""

from __future__ import annotations

import ast
import inspect
from dataclasses import fields, is_dataclass
from pathlib import Path
from types import MappingProxyType
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.product_revision_bom import (
    ProductRevisionBomFreshnessEvidence,
    SavedProductView,
    compare_product_revisions,
)
from kicad_tooling.hwrepo.product_revision_bom_models import (
    ProductRevisionBomReport,
    ProductRevisionSnapshot,
)
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory

pytestmark = pytest.mark.architecture


def test_revision_bom_freshness_owner_captures_both_selected_views() -> None:
    assert is_dataclass(ProductRevisionBomFreshnessEvidence)
    parameters = getattr(ProductRevisionBomFreshnessEvidence, "__dataclass_params__", None)
    assert parameters is not None and parameters.frozen
    assert {item.name for item in fields(ProductRevisionBomFreshnessEvidence)} == {
        "root",
        "baseline_path",
        "candidate_path",
        "baseline",
        "candidate",
    }
    annotations = get_type_hints(ProductRevisionBomFreshnessEvidence)
    assert annotations["root"] is Path
    assert annotations["baseline_path"] is Path
    assert annotations["candidate_path"] is Path
    assert annotations["baseline"] is SavedProductView
    assert annotations["candidate"] is SavedProductView
    assert get_type_hints(ProductRevisionBomFreshnessEvidence.verify)["return"] is type(None)


def test_revision_bom_comparison_uses_shared_staged_publication() -> None:
    tree = ast.parse(inspect.getsource(compare_product_revisions))
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "ProductRevisionBomFreshnessEvidence",
        "verify",
        "staged_source_bound_receipt",
        "render_product_revision_bom",
        "freeze_path_digest_inventory",
        "write_model",
    } <= calls


def test_revision_bom_artifact_inventory_is_typed_frozen_and_json_stable() -> None:
    baseline = _review_snapshot("baseline")
    candidate = _review_snapshot("candidate")
    caller_map = {"index.html": "c" * 64}
    report = ProductRevisionBomReport(
        product_id="product-a",
        baseline=baseline,
        candidate=candidate,
        variant_relation="SAME",
        product_path_relation="SAME",
        status="REVIEW",
        bom_projection=False,
        instances=(),
        parts=(),
        output_directory="build/product-revision-bom/review",
        artifacts_sha256=caller_map,
    )

    assert (
        get_type_hints(ProductRevisionBomReport, include_extras=True)["artifacts_sha256"]
        is SerializedPathDigestInventory
    )
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    caller_map["index.html"] = "f" * 64
    assert dict(report.artifacts_sha256) == {"index.html": "c" * 64}
    with pytest.raises(TypeError):
        report.artifacts_sha256["index.html"] = "f" * 64  # type: ignore[index]

    serialized = report.model_dump_json()
    assert '"artifacts_sha256":{"index.html":"' + "c" * 64 + '"}' in serialized
    restored = ProductRevisionBomReport.model_validate_json(serialized)
    assert isinstance(restored.artifacts_sha256, MappingProxyType)
    assert restored == report


def _review_snapshot(name: str) -> ProductRevisionSnapshot:
    return ProductRevisionSnapshot(
        view=f"build/product-visual/{name}/product-visual.json",
        view_sha256="a" * 64,
        product_path="examples/products/product-a/product.json",
        product_sha256="b" * 64,
        product_revision="A",
        variant_id="STANDARD",
        variant_revision="A",
        source_relation="HISTORICAL",
        view_status="REVIEW",
    )
