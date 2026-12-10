"""Guard variant-view freshness ownership and outer staged publication."""

from __future__ import annotations

import ast
import inspect
from collections.abc import MutableMapping
from dataclasses import fields, is_dataclass
from pathlib import Path
from types import MappingProxyType
from typing import cast, get_type_hints

import pytest

from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.product_variant_bom import (
    ProductVariantBomFreshnessEvidence,
    ProductVariantBomViewEvidence,
    compare_product_variants,
)
from kicad_tooling.hwrepo.product_variant_bom_models import ProductVariantBomReport
from kicad_tooling.hwrepo.product_visual_models import ProductVisualReport

pytestmark = pytest.mark.architecture


def test_variant_bom_freshness_owner_is_frozen_and_typed() -> None:
    for owner in (ProductVariantBomViewEvidence, ProductVariantBomFreshnessEvidence):
        assert is_dataclass(owner)
        parameters = getattr(owner, "__dataclass_params__", None)
        assert parameters is not None and parameters.frozen

    view_fields = {item.name for item in fields(ProductVariantBomViewEvidence)}
    assert view_fields == {"report", "staging_directory", "receipt_sha256"}
    view_types = get_type_hints(ProductVariantBomViewEvidence)
    assert view_types["staging_directory"] is Path
    assert get_type_hints(ProductVariantBomFreshnessEvidence.verify)["return"] is type(None)


def test_variant_bom_comparison_uses_factory_staging_and_rechecks_nested_views() -> None:
    tree = ast.parse(inspect.getsource(compare_product_variants))
    calls = {
        node.func.id if isinstance(node.func, ast.Name) else node.func.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
    }
    assert {
        "staged_source_bound_receipt_from_factory",
        "_capture_variant_views",
        "verify",
        "render_product_variant_bom",
        "write_model",
    } <= calls


def test_variant_bom_digest_maps_are_frozen_and_keep_json_objects() -> None:
    source_path = RepositoryPath("products/status-indicator-system/product.json")
    artifact_path = RepositoryPath("index.html")
    source_input = {source_path: Digest("a" * 64)}
    artifact_input = {artifact_path: Digest("b" * 64)}
    report = ProductVariantBomReport(
        product_id="status-indicator-system",
        product_revision="r1",
        before_variant="STANDARD",
        before_variant_revision="r1",
        after_variant="UNO_ONLY",
        after_variant_revision="r2",
        product_path=source_path,
        product_sha256=Digest("c" * 64),
        source_hashes=source_input,
        before_view_sha256=Digest("d" * 64),
        after_view_sha256=Digest("e" * 64),
        status="CURRENT",
        bom_projection=True,
        instances=(),
        parts=(),
        output_directory="build/product-variant-bom/report",
        artifacts_sha256=artifact_input,
    )

    source_input.clear()
    artifact_input.clear()

    assert dict(report.source_hashes) == {source_path: Digest("a" * 64)}
    assert dict(report.artifacts_sha256) == {artifact_path: Digest("b" * 64)}
    assert isinstance(report.source_hashes, MappingProxyType)
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    with pytest.raises(TypeError):
        cast(MutableMapping[RepositoryPath, Digest], report.artifacts_sha256)[artifact_path] = (
            Digest("f" * 64)
        )

    serialized = report.model_dump(mode="json")
    assert serialized["source_hashes"] == {str(source_path): "a" * 64}
    assert serialized["artifacts_sha256"] == {str(artifact_path): "b" * 64}
    assert ProductVariantBomReport.model_validate_json(report.model_dump_json()) == report


def test_variant_bom_freshness_copies_source_inventory() -> None:
    source_path = RepositoryPath("products/status-indicator-system/product.json")
    source_input = {source_path: Digest("a" * 64)}
    visual = ProductVisualReport(
        product_id="status-indicator-system",
        product_revision="r1",
        variant_id="STANDARD",
        variant_revision="r1",
        status="CURRENT",
        product_path=source_path,
        product_sha256=Digest("a" * 64),
        source_hashes=source_input,
        projects=(),
        instances=(),
        relations=(),
        system_projection=False,
        harness_projection=False,
        output_directory="build/product-visual/report",
    )
    view = ProductVariantBomViewEvidence(
        report=visual,
        staging_directory=Path("build/staged-view"),
        receipt_sha256=Digest("b" * 64),
    )
    freshness = ProductVariantBomFreshnessEvidence(
        root=Path("."),
        source_hashes=source_input,
        before=view,
        after=view,
    )

    source_input.clear()

    assert dict(freshness.source_hashes) == {source_path: Digest("a" * 64)}
    assert isinstance(freshness.source_hashes, MappingProxyType)
    with pytest.raises(TypeError):
        cast(MutableMapping[RepositoryPath, Digest], freshness.source_hashes)[source_path] = Digest(
            "c" * 64
        )
