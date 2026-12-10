"""Source-identity checks for selected verification-history receipts."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Literal

import pytest
from pydantic import BaseModel

from kicad_tooling.hwrepo import verification_history_evidence
from kicad_tooling.hwrepo.catalog_source_models import CatalogSourceIdentity
from kicad_tooling.hwrepo.contracts import write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary
from kicad_tooling.hwrepo.project_configuration_sources import (
    capture_project_configuration_by_id,
)
from kicad_tooling.hwrepo.project_models import ProjectKind
from kicad_tooling.hwrepo.report_receipt_access import LoadedReportReceipt
from kicad_tooling.hwrepo.review_overview_models import (
    OverviewItem,
    ReviewOverviewReport,
)
from kicad_tooling.hwrepo.source_state_models import CurrentProjectSourceIdentity
from tests.mcp_parity_support import parity_workspace

pytestmark = pytest.mark.template_checkout
MANIFEST = "examples/projects/controller/project.json"


def _summary_bytes(
    status: Literal["PASS", "FAIL"],
    toolchains_catalog_source: CatalogSourceIdentity | None,
) -> bytes:
    summary = ValidationSummary(
        timestamp_utc="2026-11-16T00:00:00Z",
        checked_commit="a" * 40,
        project_id="controller",
        project_kind=ProjectKind.PCB,
        toolchains_catalog_source=toolchains_catalog_source,
        checks={},
        status=status,
        artifacts_sha256={},
    )
    return summary.model_dump_json().encode("utf-8")


def test_history_receipt_hash_matches_the_bytes_parsed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    configuration_sources = capture_project_configuration_by_id(root, "controller")
    overview_dir = root / "build" / "review-history"
    receipt_path = overview_dir / "summary.json"
    receipt_path.parent.mkdir(parents=True)
    captured_bytes = _summary_bytes("PASS", configuration_sources.toolchains_catalog_source)
    replacement_bytes = _summary_bytes("FAIL", configuration_sources.toolchains_catalog_source)
    receipt_path.write_bytes(captured_bytes)
    index_path = overview_dir / "index.html"
    index_path.write_text("<html>synthetic history</html>\n", encoding="utf-8")
    overview_path = overview_dir / "overview.json"
    item = OverviewItem(
        kind="native",
        selected_path=receipt_path.relative_to(root).as_posix(),
        status="PASS",
        freshness="CURRENT",
        report_sha256=hashlib.sha256(captured_bytes).hexdigest(),
    )
    write_model(
        overview_path,
        ReviewOverviewReport(
            project_id="controller",
            project_manifest=MANIFEST,
            project_manifest_sha256=digest(root / MANIFEST),
            toolchain_id="kicad-10.0.5",
            kicad_version="10.0.5",
            toolchains_catalog_source=configuration_sources.toolchains_catalog_source,
            current_source_hashes={},
            items=(item,),
            output_directory=str(overview_dir),
            artifacts_sha256={"index.html": digest(index_path)},
        ),
    )

    read_receipt = verification_history_evidence.read_report_receipt
    read_count = 0

    def replace_before_read(path: Path, model: type[BaseModel]) -> LoadedReportReceipt[BaseModel]:
        nonlocal read_count
        if path == receipt_path:
            read_count += 1
            receipt_path.write_bytes(replacement_bytes)
        return read_receipt(path, model)

    monkeypatch.setattr(
        verification_history_evidence,
        "read_report_receipt",
        replace_before_read,
    )

    snapshot = verification_history_evidence.load_snapshot(
        root,
        "controller",
        overview_path,
        CurrentProjectSourceIdentity({}, digest(root / MANIFEST)),
    )

    assert read_count == 1
    assert snapshot.evidence[0].integrity == "STALE"
    assert snapshot.native is None
    assert any("overview hash" in issue for issue in snapshot.evidence[0].issues)
