"""Supplier offer timelines preserve point, quantity, and currency scope."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from mcp import Client
from pydantic import JsonValue

from kicad_tooling.hwrepo import supplier_timeline as supplier_timeline_service
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.source_state_models import (
    SourceInventoryFreshnessReason,
    SourceInventoryFreshnessStatus,
)
from kicad_tooling.hwrepo.supplier_timeline import build_supplier_timeline
from kicad_tooling.hwrepo.supplier_timeline_models import (
    SupplierTimelinePointSelection,
    SupplierTimelineReport,
)
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity
from tests.supplier_analysis_support import (
    assert_supplier_digest_inventories_are_frozen,
    mark_parts_input_unavailable,
    supplier_inputs,
    supplier_timeline_snapshots,
)

pytestmark = pytest.mark.template_checkout


def _points(
    before: Path, middle: Path, after: Path, future: Path
) -> tuple[SupplierTimelinePointSelection, ...]:
    return tuple(
        SupplierTimelinePointSelection(label=label, snapshot=path.as_posix())
        for label, path in (
            ("early", before),
            ("middle", middle),
            ("recent", after),
            ("future", future),
        )
    )


def test_ordered_currency_scoped_history_gaps_and_freshness(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    middle, future = supplier_timeline_snapshots(root, before, after)
    report = build_supplier_timeline(
        root,
        "controller",
        parts,
        _points(before, middle, after, future),
        date(2026, 10, 30),
        3,
        Path("build/supplier-timeline/history"),
    )

    assert tuple(point.label for point in report.points) == ("early", "middle", "recent", "future")
    assert tuple(point.snapshot.freshness for point in report.points) == (
        "STALE",
        "STALE",
        "CURRENT",
        "FUTURE",
    )
    assert report.currencies == ("EUR", "USD")
    assert report.schema_version == "3"
    assert report.parts_source_current
    assert report.parts_source_freshness is not None
    assert report.parts_source_freshness.status is SourceInventoryFreshnessStatus.CURRENT
    assert report.parts_source_comparison_basis is not None
    assert report.parts_source_comparison_basis.comparison.freshness_record() == (
        report.parts_source_freshness
    )
    assert report.parts_source_freshness_status is SourceInventoryFreshnessStatus.CURRENT
    series = {(item.supplier, item.currency): item for item in report.series}
    usd_a = series[("Supplier-A", "USD")]
    assert tuple(item is None for item in usd_a.observations) == (False, True, False, False)
    assert tuple(None if item is None else item.extended_minor for item in usd_a.observations) == (
        1200,
        None,
        1000,
        900,
    )
    assert series[("Supplier-A", "EUR")].observations[1] is not None
    assert series[("Supplier-A", "EUR")].observations[0] is None
    assert tuple(item is None for item in series[("Supplier-D", "USD")].observations) == (
        True,
        False,
        True,
        True,
    )
    assert series[("Supplier-C", "USD")].observations[2] is not None
    assert series[("Supplier-C", "USD")].observations[3] is None
    missing_price = series[("Supplier-B", "EUR")].observations[2]
    assert missing_price is not None and missing_price.status == "MISSING_PRICE"
    assert not report.purchase_authorized and not report.build_authorized
    assert_supplier_digest_inventories_are_frozen(report)
    assert any("future" in issue for issue in report.issues)
    assert any("stale" in issue for issue in report.issues)

    output = Path(report.output_directory)
    assert read_model(output / "supplier-timeline.json", SupplierTimelineReport) == report
    html = (output / "index.html").read_text(encoding="utf-8")
    assert "No offer recorded." in html
    assert "EUR" in html and "USD" in html
    assert "Current basis: project manifest" in html
    assert "Full comparison is in the JSON receipt." in html
    freshness_markup = html.split("parts source freshness:", 1)[1].split("</p>", 1)[0]
    assert "<strong>CURRENT</strong>" in freshness_markup
    assert "not live stock checks" in html
    for name, checksum in report.artifacts_sha256.items():
        assert digest(output / name) == checksum
    assert (output / "snapshot-04.json").is_file()
    source_path = next(iter(report.parts_source_hashes))
    (root / source_path).write_text("changed", encoding="utf-8")
    stale = build_supplier_timeline(
        root,
        "controller",
        parts,
        _points(before, middle, after, future),
        date(2026, 10, 30),
        3,
        Path("build/supplier-timeline/stale-source"),
    )
    assert not stale.parts_source_current
    assert stale.parts_source_freshness is not None
    assert stale.parts_source_freshness.status is SourceInventoryFreshnessStatus.STALE
    assert (
        stale.parts_source_freshness.reason
        is SourceInventoryFreshnessReason.SOURCE_CHANGED_OR_MISSING
    )
    assert stale.parts_source_freshness_status is SourceInventoryFreshnessStatus.STALE
    assert stale.parts_source_comparison_basis is not None
    assert stale.parts_source_comparison_basis.comparison.freshness_record() == (
        stale.parts_source_freshness
    )
    assert any("Parts source is stale" in issue for issue in stale.issues)


def test_unavailable_parts_source_stays_distinct_in_timeline_and_html(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    middle, future = supplier_timeline_snapshots(root, before, after)
    try:
        unavailable_path = mark_parts_input_unavailable(root, parts)
    except OSError as exc:
        pytest.skip(f"symlink creation is unavailable: {exc}")

    report = build_supplier_timeline(
        root,
        "controller",
        parts,
        _points(before, middle, after, future),
        date(2026, 10, 30),
        20,
        Path("build/supplier-timeline/unavailable-source"),
    )

    assert report.schema_version == "3"
    assert not report.parts_source_current
    assert report.parts_source_freshness is not None
    assert report.parts_source_freshness.status is SourceInventoryFreshnessStatus.UNAVAILABLE
    assert report.parts_source_freshness.reason is SourceInventoryFreshnessReason.SOURCE_UNAVAILABLE
    assert report.parts_source_freshness.path == unavailable_path
    assert report.parts_source_comparison_basis is not None
    assert unavailable_path in report.parts_source_comparison_basis.comparison.unavailable_paths
    assert report.parts_source_comparison_basis.comparison.freshness_record() == (
        report.parts_source_freshness
    )
    assert report.parts_source_freshness_status is SourceInventoryFreshnessStatus.UNAVAILABLE
    assert any("Parts source is unavailable:" in issue for issue in report.issues)
    html = (Path(report.output_directory) / "index.html").read_text(encoding="utf-8")
    freshness_markup = html.split("parts source freshness:", 1)[1].split("</p>", 1)[0]
    assert "<strong>UNAVAILABLE</strong>" in freshness_markup


def test_v2_timeline_report_remains_readable_without_comparison_basis(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    middle, future = supplier_timeline_snapshots(root, before, after)
    report = build_supplier_timeline(
        root,
        "controller",
        parts,
        _points(before, middle, after, future),
        date(2026, 10, 30),
        3,
        Path("build/supplier-timeline/v2-compatibility"),
    )
    legacy = report.model_dump(mode="json", exclude={"parts_source_comparison_basis"})
    legacy["schema_version"] = "2"

    parsed = SupplierTimelineReport.model_validate_json(json.dumps(legacy), strict=True)

    assert parsed.schema_version == "2"
    assert parsed.parts_source_freshness is not None
    assert parsed.parts_source_comparison_basis is None


def test_timeline_requires_distinct_labels_and_three_points(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    middle, future = supplier_timeline_snapshots(root, before, after)
    points = _points(before, middle, after, future)
    with pytest.raises(ValueError, match="between 3 and 32"):
        build_supplier_timeline(root, "controller", parts, points[:2], date(2026, 10, 30), 3)
    duplicates = (points[0], points[1], points[0])
    with pytest.raises(ValueError, match="labels must be unique"):
        build_supplier_timeline(root, "controller", parts, duplicates, date(2026, 10, 30), 3)


def test_snapshot_change_during_render_leaves_no_partial_receipt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    middle, future = supplier_timeline_snapshots(root, before, after)
    selected = _points(before, middle, after, future)
    original_render = supplier_timeline_service.render_supplier_timeline

    def mutate_then_render(report: SupplierTimelineReport) -> str:
        future.write_bytes(future.read_bytes() + b"\n")
        return original_render(report)

    monkeypatch.setattr(
        supplier_timeline_service,
        "render_supplier_timeline",
        mutate_then_render,
    )
    relative_output = Path("build/supplier-timeline/stale-during-render")
    output = root / relative_output
    with pytest.raises(ValueError, match="changed during receipt publication"):
        build_supplier_timeline(
            root,
            "controller",
            parts,
            selected,
            date(2026, 10, 30),
            3,
            relative_output,
        )

    assert not output.exists()
    assert not tuple(output.parent.glob(f".{output.name}.*"))


class _SupplierTimelineParity(McpParityHarness):
    async def _case_test_cli_mcp_supplier_timeline_parity(self) -> None:
        parts, before, after, _ = supplier_inputs(self.root)
        middle, future = supplier_timeline_snapshots(self.root, before, after)
        selected = _points(before, middle, after, future)
        cli_args = [
            value
            for point in selected
            for value in ("--snapshot", f"{point.label}={point.snapshot}")
        ]
        cli = await self.cli(
            "kicad_tooling.supplier_timeline",
            SupplierTimelineReport,
            "--project",
            "controller",
            "--parts-receipt",
            str(parts),
            *cli_args,
            "--as-of",
            "2026-10-30",
            "--max-age-days",
            "3",
            "--output",
            "build/supplier-timeline/cli",
        )
        arguments: dict[str, JsonValue] = {
            "project_id": "controller",
            "view_id": "mcp",
            "parts_receipt": parts.relative_to(self.root).as_posix(),
            "points": [
                {
                    "label": str(item.label),
                    "snapshot": Path(item.snapshot).relative_to(self.root).as_posix(),
                }
                for item in selected
            ],
            "as_of": "2026-10-30",
            "max_age_days": 3,
        }
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue(
                (await client.call_tool("export_supplier_timeline", arguments)).is_error
            )
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp_report = await self.call(
                client, "export_supplier_timeline", SupplierTimelineReport, arguments
            )
        self.receipt_equal(cli, mcp_report, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp_report.output_directory) / "index.html").read_bytes(),
        )


@pytest.mark.parity_lint
def test_cli_mcp_supplier_timeline_parity() -> None:
    run_mcp_parity(
        _SupplierTimelineParity,
        "_case_test_cli_mcp_supplier_timeline_parity",
    )
