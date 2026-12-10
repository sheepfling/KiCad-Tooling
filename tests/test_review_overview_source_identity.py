"""Review overview source and artifact inventories are immutable evidence."""

from __future__ import annotations

from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.catalog_source_models import CatalogSourceIdentity
from kicad_tooling.hwrepo.review_overview_models import (
    OverviewItem,
    ReviewOverviewReport,
)
from kicad_tooling.hwrepo.source_state_models import SerializedPathDigestInventory

pytestmark = pytest.mark.evidence_lint


def test_overview_source_inventories_are_copied_frozen_and_serialized() -> None:
    item_hashes = {"projects/demo/main.kicad_sch": "a" * 64}
    current_hashes = {"projects/demo/main.kicad_sch": "a" * 64}
    artifact_hashes = {"index.html": "b" * 64}
    catalog_source = CatalogSourceIdentity(path="catalog/toolchains.json", sha256="f" * 64)
    item = OverviewItem(kind="native", source_hashes=item_hashes)
    report = ReviewOverviewReport(
        project_id="demo",
        project_manifest="projects/demo/project.json",
        project_manifest_sha256="c" * 64,
        toolchain_id="kicad",
        kicad_version="10.0.5",
        toolchains_catalog_source=catalog_source,
        current_source_hashes=current_hashes,
        items=(item,),
        output_directory="build/review-overview/demo",
        artifacts_sha256=artifact_hashes,
    )

    item_hashes.clear()
    current_hashes.clear()
    artifact_hashes.clear()
    expected_source = {"projects/demo/main.kicad_sch": "a" * 64}
    expected_artifacts = {"index.html": "b" * 64}
    assert item.source_hashes == expected_source
    assert report.current_source_hashes == expected_source
    assert report.artifacts_sha256 == expected_artifacts
    assert report.toolchains_catalog_source == catalog_source

    with pytest.raises(TypeError):
        item.source_hashes["projects/demo/child.kicad_sch"] = "d" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        report.current_source_hashes["projects/demo/child.kicad_sch"] = "d" * 64  # type: ignore[index]
    with pytest.raises(TypeError):
        report.artifacts_sha256["report.json"] = "e" * 64  # type: ignore[index]

    item_fields = get_type_hints(OverviewItem, include_extras=True)
    report_fields = get_type_hints(ReviewOverviewReport, include_extras=True)
    assert item_fields["source_hashes"] == SerializedPathDigestInventory
    assert report_fields["current_source_hashes"] == SerializedPathDigestInventory
    assert report_fields["artifacts_sha256"] == SerializedPathDigestInventory
    assert report_fields["toolchains_catalog_source"] == CatalogSourceIdentity | None
    serialized = report.model_dump(mode="json")
    assert type(serialized["items"][0]["source_hashes"]) is dict
    assert serialized["items"][0]["source_hashes"] == expected_source
    assert serialized["current_source_hashes"] == expected_source
    assert serialized["artifacts_sha256"] == expected_artifacts
    assert serialized["toolchains_catalog_source"] == {
        "path": "catalog/toolchains.json",
        "sha256": "f" * 64,
    }

    restored = ReviewOverviewReport.model_validate_json(report.model_dump_json())
    assert restored.items[0].source_hashes == expected_source
    assert restored.current_source_hashes == expected_source
    assert restored.artifacts_sha256 == expected_artifacts
    assert restored.toolchains_catalog_source == catalog_source
