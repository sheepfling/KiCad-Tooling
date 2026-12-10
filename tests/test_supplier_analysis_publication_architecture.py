"""Architecture contracts for supplier-analysis evidence and publication."""

from __future__ import annotations

import ast
import inspect
from dataclasses import fields, is_dataclass
from pathlib import Path
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.model_primitives import Digest, RepositoryPath
from kicad_tooling.hwrepo.source_state_models import (
    SerializedPathDigestInventory,
    SourceInventoryComparisonBasis,
    SourceInventoryFreshnessRecord,
)
from kicad_tooling.hwrepo.supplier_analysis import compare_supplier_snapshots
from kicad_tooling.hwrepo.supplier_analysis_inputs import (
    SupplierAnalysisInputs,
    SupplierInputsFreshnessEvidence,
)
from kicad_tooling.hwrepo.supplier_analysis_models import (
    SupplierAnalysisReport,
    SupplierSourceComparisonBasis,
)
from kicad_tooling.hwrepo.supplier_timeline import _retain_inputs, build_supplier_timeline
from kicad_tooling.hwrepo.supplier_timeline_models import SupplierTimelineReport

pytestmark = pytest.mark.architecture


def test_supplier_freshness_owner_is_frozen_and_typed() -> None:
    assert is_dataclass(SupplierInputsFreshnessEvidence)
    parameters = getattr(SupplierInputsFreshnessEvidence, "__dataclass_params__", None)
    assert parameters is not None and parameters.frozen
    assert {item.name for item in fields(SupplierInputsFreshnessEvidence)} == {
        "root",
        "project_id",
        "parts_receipt",
        "snapshot_paths",
        "captured_inputs",
    }
    annotations = get_type_hints(SupplierInputsFreshnessEvidence)
    assert annotations["root"] is Path
    assert annotations["project_id"] is str
    assert annotations["parts_receipt"] is Path
    assert annotations["snapshot_paths"] == tuple[Path, ...]
    assert annotations["captured_inputs"] is SupplierAnalysisInputs


def test_both_supplier_reports_use_the_shared_staged_publisher() -> None:
    for operation in (compare_supplier_snapshots, build_supplier_timeline):
        tree = ast.parse(inspect.getsource(operation))
        calls = {
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        }
        assert "SupplierInputsFreshnessEvidence" in calls
        assert "staged_source_bound_receipt" in calls


def test_supplier_report_schema_uses_shared_typed_freshness_state() -> None:
    for model in (SupplierAnalysisReport, SupplierTimelineReport):
        assert model.model_fields["parts_source_current"].annotation is bool
        assert model.model_fields["parts_source_freshness"].default is None
        assert (
            SourceInventoryFreshnessRecord
            in get_type_hints(model)["parts_source_freshness"].__args__
        )
    assert SupplierAnalysisReport.model_fields["schema_version"].default == "4"
    assert SupplierTimelineReport.model_fields["schema_version"].default == "3"
    assert (
        SupplierSourceComparisonBasis.model_fields["comparison"].annotation
        is SourceInventoryComparisonBasis
    )
    for model in (SupplierAnalysisReport, SupplierTimelineReport):
        assert model.model_fields["parts_source_comparison_basis"].annotation == (
            SupplierSourceComparisonBasis | None
        )


def test_supplier_report_digest_maps_use_the_serialized_inventory_contract() -> None:
    assert (
        get_type_hints(_retain_inputs, include_extras=True)["return"]
        == dict[RepositoryPath, Digest]
    )
    for model in (SupplierAnalysisReport, SupplierTimelineReport):
        annotations = get_type_hints(model, include_extras=True)
        for field_name in (
            "parts_source_hashes",
            "parts_input_hashes",
            "artifacts_sha256",
        ):
            assert annotations[field_name] == SerializedPathDigestInventory
