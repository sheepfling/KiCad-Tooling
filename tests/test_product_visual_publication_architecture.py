"""Architecture contracts for source-bound product-visual publication."""

from __future__ import annotations

import ast
import inspect
from collections.abc import MutableMapping
from dataclasses import fields, is_dataclass
from types import MappingProxyType
from typing import cast, get_type_hints

import pytest

from kicad_tooling.hwrepo.discovery import ProjectRegistrySnapshot
from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.product_catalog_inputs import ProductCatalogInputs
from kicad_tooling.hwrepo.product_harness_observations import ProductHarnessObservationCapture
from kicad_tooling.hwrepo.product_source_inputs import ProductFileIdentity, ProductIndexDocument
from kicad_tooling.hwrepo.product_validation_inputs import ProductSupportingFileCapture
from kicad_tooling.hwrepo.product_visual import (
    ProductVisualFreshnessEvidence,
    build_product_visual,
)
from kicad_tooling.hwrepo.product_visual_models import (
    ProductProjectIdentity,
    ProductVisualReport,
)
from kicad_tooling.hwrepo.project_configuration_sources import ProjectConfigurationSelection

pytestmark = pytest.mark.architecture


def test_product_visual_freshness_owner_is_frozen_and_carries_complete_inputs() -> None:
    assert is_dataclass(ProductVisualFreshnessEvidence)
    parameters = getattr(ProductVisualFreshnessEvidence, "__dataclass_params__", None)
    assert parameters is not None and parameters.frozen
    names = {item.name for item in fields(ProductVisualFreshnessEvidence)}
    assert names == {
        "root",
        "registry_snapshot",
        "catalog_inputs",
        "index_document",
        "product_file",
        "supporting_files",
        "project_configuration_selection",
        "project_ids",
        "projects",
        "harness_observations",
    }
    annotations = get_type_hints(ProductVisualFreshnessEvidence)
    assert annotations["registry_snapshot"] is ProjectRegistrySnapshot
    assert annotations["catalog_inputs"] is ProductCatalogInputs
    assert annotations["index_document"] is ProductIndexDocument
    assert annotations["product_file"] is ProductFileIdentity
    assert annotations["supporting_files"] is ProductSupportingFileCapture
    assert annotations["project_configuration_selection"] is ProjectConfigurationSelection
    assert annotations["projects"] == tuple[ProductProjectIdentity, ...]
    assert annotations["harness_observations"] is ProductHarnessObservationCapture


def test_product_visual_service_uses_shared_staged_publication_owner() -> None:
    tree = ast.parse(inspect.getsource(build_product_visual))
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "staged_source_bound_receipt"
        for node in ast.walk(tree)
    )


def test_product_visual_digest_maps_are_frozen_and_keep_json_objects() -> None:
    project_source_path = RepositoryPath("projects/controller/project.kicad_pro")
    source_path = RepositoryPath("products/status-indicator-system/product.json")
    artifact_path = RepositoryPath("index.html")
    project_input = {project_source_path: Digest("a" * 64)}
    source_input = {source_path: Digest("b" * 64)}
    artifact_input = {artifact_path: Digest("c" * 64)}
    project = ProductProjectIdentity(
        project_id="controller",
        source_hashes=project_input,
        status="CURRENT",
    )
    report = ProductVisualReport(
        product_id="status-indicator-system",
        product_revision="r1",
        variant_id="STANDARD",
        variant_revision="r1",
        status="CURRENT",
        product_path=source_path,
        product_sha256=Digest("d" * 64),
        source_hashes=source_input,
        projects=(project,),
        instances=(),
        relations=(),
        system_projection=False,
        harness_projection=False,
        output_directory="build/product-visual/report",
        artifacts_sha256=artifact_input,
    )

    project_input.clear()
    source_input.clear()
    artifact_input.clear()

    assert dict(project.source_hashes) == {project_source_path: Digest("a" * 64)}
    assert dict(report.source_hashes) == {source_path: Digest("b" * 64)}
    assert dict(report.projects[0].source_hashes) == {project_source_path: Digest("a" * 64)}
    assert dict(report.artifacts_sha256) == {artifact_path: Digest("c" * 64)}
    assert isinstance(project.source_hashes, MappingProxyType)
    assert isinstance(report.source_hashes, MappingProxyType)
    assert isinstance(report.artifacts_sha256, MappingProxyType)
    with pytest.raises(TypeError):
        cast(MutableMapping[RepositoryPath, Digest], report.source_hashes)[source_path] = Digest(
            "e" * 64
        )

    serialized = report.model_dump(mode="json")
    assert serialized["source_hashes"] == {str(source_path): "b" * 64}
    assert serialized["artifacts_sha256"] == {str(artifact_path): "c" * 64}
    assert serialized["projects"][0]["source_hashes"] == {str(project_source_path): "a" * 64}
    assert ProductVisualReport.model_validate_json(report.model_dump_json()) == report
