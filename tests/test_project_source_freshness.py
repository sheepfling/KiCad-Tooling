"""Behavior of the shared captured-source freshness comparison."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest

from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.project_models import ProjectConfig
from kicad_tooling.hwrepo.project_source_hashes import compare_source_inventory_freshness
from kicad_tooling.hwrepo.review_overview_evidence import ReviewContext, source_mismatch
from kicad_tooling.hwrepo.source_state_models import (
    SourceHashComparisonMode,
    SourceInventoryFreshnessReason,
    SourceInventoryFreshnessRecord,
    SourceInventoryFreshnessResult,
    SourceInventoryFreshnessStatus,
)

pytestmark = pytest.mark.evidence_lint


def _source(root: Path, relative: str, content: bytes) -> str:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return digest(path)


def test_exact_inventory_reports_current_only_for_matching_scope_and_digests(
    tmp_path: Path,
) -> None:
    path = "projects/controller/main.kicad_sch"
    current = {path: _source(tmp_path, path, b"source")}

    result = compare_source_inventory_freshness(
        tmp_path,
        current,
        current,
        mode=SourceHashComparisonMode.EXACT_INVENTORY,
    )

    assert result.status is SourceInventoryFreshnessStatus.CURRENT
    assert result.reason is None
    assert result.path is None
    assert result.is_current
    assert result.message is None


def test_exact_inventory_distinguishes_a_source_scope_change(tmp_path: Path) -> None:
    source = "projects/controller/main.kicad_sch"
    added = "projects/controller/child.kicad_sch"
    current = {
        source: _source(tmp_path, source, b"source"),
        added: _source(tmp_path, added, b"child"),
    }

    result = compare_source_inventory_freshness(
        tmp_path,
        current,
        {source: current[source]},
        mode=SourceHashComparisonMode.EXACT_INVENTORY,
    )

    assert result.status is SourceInventoryFreshnessStatus.STALE
    assert result.reason is SourceInventoryFreshnessReason.EXACT_INVENTORY_DIFFERS
    assert result.path is None
    assert result.message == "Declared source inventory differs from the current project source."


def test_expected_paths_can_bind_an_input_outside_the_project_source_inventory(
    tmp_path: Path,
) -> None:
    project_source = "projects/controller/main.kicad_sch"
    catalog_input = "catalog/parts.json"
    current = {project_source: _source(tmp_path, project_source, b"source")}
    expected = {catalog_input: _source(tmp_path, catalog_input, b"catalog")}

    result = compare_source_inventory_freshness(
        tmp_path,
        current,
        expected,
        mode=SourceHashComparisonMode.EXPECTED_PATHS,
    )

    assert result.is_current
    assert result.message is None


def test_expected_paths_reports_changed_and_missing_inputs(tmp_path: Path) -> None:
    path = "catalog/parts.json"
    _source(tmp_path, path, b"new catalog")

    changed = compare_source_inventory_freshness(
        tmp_path,
        {},
        {path: "a" * 64},
        mode=SourceHashComparisonMode.EXPECTED_PATHS,
    )
    missing = compare_source_inventory_freshness(
        tmp_path,
        {},
        {"catalog/missing.json": "b" * 64},
        mode=SourceHashComparisonMode.EXPECTED_PATHS,
    )

    assert changed.status is SourceInventoryFreshnessStatus.STALE
    assert changed.reason is SourceInventoryFreshnessReason.SOURCE_CHANGED_OR_MISSING
    assert changed.message == f"Source or input changed or is missing: {path}"
    assert missing.status is SourceInventoryFreshnessStatus.STALE
    assert missing.reason is SourceInventoryFreshnessReason.SOURCE_CHANGED_OR_MISSING
    assert missing.message == "Source or input changed or is missing: catalog/missing.json"


def test_expected_paths_reports_unavailable_linked_inputs(tmp_path: Path) -> None:
    target = tmp_path / "outside.json"
    target.write_text("catalog", encoding="utf-8")
    linked = tmp_path / "catalog" / "parts.json"
    linked.parent.mkdir()
    try:
        linked.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"symlink creation is unavailable: {exc}")

    result = compare_source_inventory_freshness(
        tmp_path,
        {},
        {"catalog/parts.json": "a" * 64},
        mode=SourceHashComparisonMode.EXPECTED_PATHS,
    )

    assert result.status is SourceInventoryFreshnessStatus.UNAVAILABLE
    assert result.reason is SourceInventoryFreshnessReason.SOURCE_UNAVAILABLE
    assert result.path == "catalog/parts.json"
    assert result.message == "Source or input is unavailable: catalog/parts.json"


@pytest.mark.parametrize(
    "result",
    (
        SourceInventoryFreshnessResult(SourceInventoryFreshnessStatus.CURRENT),
        SourceInventoryFreshnessResult(
            SourceInventoryFreshnessStatus.STALE,
            SourceInventoryFreshnessReason.SOURCE_CHANGED_OR_MISSING,
            "catalog/parts.json",
        ),
        SourceInventoryFreshnessResult(
            SourceInventoryFreshnessStatus.UNAVAILABLE,
            SourceInventoryFreshnessReason.SOURCE_UNAVAILABLE,
            "catalog/parts.json",
        ),
    ),
)
def test_persisted_freshness_record_roundtrips_all_states(
    result: SourceInventoryFreshnessResult,
) -> None:
    record = SourceInventoryFreshnessRecord.from_result(result)

    assert (
        SourceInventoryFreshnessRecord.model_validate_json(record.model_dump_json(), strict=True)
        == record
    )


def test_persisted_freshness_record_rejects_inconsistent_state() -> None:
    with pytest.raises(ValueError, match="Unavailable source results require a path"):
        SourceInventoryFreshnessRecord(
            status=SourceInventoryFreshnessStatus.UNAVAILABLE,
            reason=SourceInventoryFreshnessReason.SOURCE_UNAVAILABLE,
        )


def test_overview_compatibility_adapter_preserves_the_former_string_result(tmp_path: Path) -> None:
    path = "projects/controller/main.kicad_sch"
    current = {path: _source(tmp_path, path, b"source")}
    context = ReviewContext(tmp_path, "controller", cast(ProjectConfig, None), current)

    assert source_mismatch(context, current, exact_scope=True) is None
    assert source_mismatch(context, {path: "a" * 64}, exact_scope=False) == (
        f"Source or input changed or is missing: {path}"
    )
