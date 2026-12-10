"""Dated offer comparisons keep packaging, currency, and identity limits visible."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from mcp import Client
from pydantic import ValidationError

from kicad_tooling.hwrepo import supplier_analysis as supplier_analysis_service
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.source_state_models import (
    SourceInventoryFreshnessReason,
    SourceInventoryFreshnessStatus,
)
from kicad_tooling.hwrepo.sourcing_models import SourcingSnapshot
from kicad_tooling.hwrepo.supplier_analysis import compare_supplier_snapshots
from kicad_tooling.hwrepo.supplier_analysis_models import SupplierAnalysisReport
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity
from tests.supplier_analysis_support import (
    assert_supplier_digest_inventories_are_frozen,
    mark_parts_input_unavailable,
    supplier_inputs,
)

pytestmark = pytest.mark.template_checkout


def test_dated_offers_packaging_currency_and_missing_fields(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, part_id = supplier_inputs(root)
    report = compare_supplier_snapshots(
        root,
        "controller",
        parts,
        before,
        after,
        date(2026, 10, 30),
        3,
        Path("build/supplier-analysis/control"),
    )
    assert report.before.freshness == "STALE" and report.after.freshness == "CURRENT"
    assert report.before.validation_status == report.after.validation_status == "PASS"
    assert report.schema_version == "4"
    assert report.parts_source_current
    assert report.parts_source_freshness is not None
    assert report.parts_source_freshness.status is SourceInventoryFreshnessStatus.CURRENT
    assert report.parts_source_comparison_basis is not None
    assert report.parts_source_comparison_basis.comparison.freshness_record() == (
        report.parts_source_freshness
    )
    assert report.parts_source_comparison_basis.comparison.expected_hashes == {
        **report.parts_source_hashes,
        **report.parts_input_hashes,
    }
    assert report.parts_source_freshness_status is SourceInventoryFreshnessStatus.CURRENT
    assert report.currencies == ("EUR", "USD")
    prices = {item.supplier: item for item in report.offers}
    before_cost = prices["Supplier-A"].before
    after_cost = prices["Supplier-A"].after
    assert before_cost is not None and after_cost is not None
    assert before_cost.part_id == part_id and before_cost.order_quantity == 10
    assert before_cost.extended_minor == 1200 and after_cost.extended_minor == 1000
    assert before_cost.requested_quantity == 7
    assert prices["Supplier-B"].after is not None
    assert prices["Supplier-B"].after.status == "MISSING_PRICE"
    assert prices["Supplier-B"].before is None
    assert prices["Supplier-B"].change == "NOT_RECORDED_BEFORE"
    assert prices["Supplier-C"].after is not None
    assert prices["Supplier-C"].after.status == "PACKAGING_UNKNOWN"
    assert any("multiple currencies" in issue for issue in report.issues)
    assert not report.purchase_authorized and not report.build_authorized
    assert_supplier_digest_inventories_are_frozen(report)
    output = Path(report.output_directory)
    assert read_model(output / "supplier-analysis.json", SupplierAnalysisReport) == report
    html = (output / "index.html").read_text(encoding="utf-8")
    assert "Extended 1,200 USD minor units" in html and "unavailable" in html
    assert "No record before" in html
    assert "does not infer that an offer was added or removed" in html
    assert "Current basis: project manifest" in html
    assert "Full comparison is in the JSON receipt." in html
    freshness_markup = html.split("parts source freshness:", 1)[1].split("</p>", 1)[0]
    assert "<strong>CURRENT</strong>" in freshness_markup
    for name, checksum in report.artifacts_sha256.items():
        assert digest(output / name) == checksum


def test_unresolved_identity_and_source_change(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root, unresolved=True)
    report = compare_supplier_snapshots(
        root,
        "controller",
        parts,
        before,
        after,
        date(2026, 10, 30),
        20,
        Path("build/supplier-analysis/unresolved"),
    )
    assert report.unresolved_references == ("R2",)
    assert report.before.freshness == "CURRENT"
    assert any("Fitted references lack" in issue for issue in report.issues)
    source_name = next(iter(report.parts_source_hashes))
    (root / source_name).write_text("changed", encoding="utf-8")
    stale = compare_supplier_snapshots(
        root,
        "controller",
        parts,
        before,
        after,
        date(2026, 10, 30),
        20,
        Path("build/supplier-analysis/stale-source"),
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


def test_unavailable_parts_source_stays_distinct_in_report_and_html(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    try:
        unavailable_path = mark_parts_input_unavailable(root, parts)
    except OSError as exc:
        pytest.skip(f"symlink creation is unavailable: {exc}")

    report = compare_supplier_snapshots(
        root,
        "controller",
        parts,
        before,
        after,
        date(2026, 10, 30),
        20,
        Path("build/supplier-analysis/unavailable-source"),
    )

    assert report.schema_version == "4"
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


def test_v1_supplier_report_remains_readable_without_reconstructed_status(
    tmp_path: Path,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    report = compare_supplier_snapshots(
        root,
        "controller",
        parts,
        before,
        after,
        date(2026, 10, 30),
        20,
        Path("build/supplier-analysis/v1-compatibility"),
    )
    old_receipt = report.model_dump(
        mode="json",
        exclude={"parts_source_freshness", "parts_source_comparison_basis"},
    )
    old_receipt["schema_version"] = "1"
    for offer in old_receipt["offers"]:
        if offer["change"] == "NOT_RECORDED_BEFORE":
            offer["change"] = "ADDED"
        elif offer["change"] == "NOT_RECORDED_AFTER":
            offer["change"] = "REMOVED"

    parsed = SupplierAnalysisReport.model_validate_json(json.dumps(old_receipt), strict=True)

    assert parsed.schema_version == "1"
    assert parsed.parts_source_current
    assert parsed.parts_source_freshness is None
    assert parsed.parts_source_freshness_status is SourceInventoryFreshnessStatus.CURRENT


def test_v2_supplier_report_preserves_legacy_added_removed_labels(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    report = compare_supplier_snapshots(
        root,
        "controller",
        parts,
        before,
        after,
        date(2026, 10, 30),
        20,
        Path("build/supplier-analysis/v2-compatibility"),
    )
    old_receipt = report.model_dump(mode="json", exclude={"parts_source_comparison_basis"})
    old_receipt["schema_version"] = "2"
    for offer in old_receipt["offers"]:
        if offer["change"] == "NOT_RECORDED_BEFORE":
            offer["change"] = "ADDED"
        elif offer["change"] == "NOT_RECORDED_AFTER":
            offer["change"] = "REMOVED"

    parsed = SupplierAnalysisReport.model_validate_json(json.dumps(old_receipt), strict=True)

    assert parsed.schema_version == "2"
    assert any(item.change == "ADDED" for item in parsed.offers)
    assert parsed.parts_source_freshness is not None


def test_v3_supplier_report_remains_readable_without_comparison_basis(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    report = compare_supplier_snapshots(
        root,
        "controller",
        parts,
        before,
        after,
        date(2026, 10, 30),
        3,
        Path("build/supplier-analysis/v3-compatibility"),
    )
    old_receipt = report.model_dump(mode="json", exclude={"parts_source_comparison_basis"})
    old_receipt["schema_version"] = "3"

    parsed = SupplierAnalysisReport.model_validate_json(json.dumps(old_receipt), strict=True)

    assert parsed.schema_version == "3"
    assert parsed.parts_source_freshness is not None
    assert parsed.parts_source_comparison_basis is None


def test_v4_freshness_must_replay_from_retained_comparison_basis(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    report = compare_supplier_snapshots(
        root,
        "controller",
        parts,
        before,
        after,
        date(2026, 10, 30),
        3,
        Path("build/supplier-analysis/replay-basis"),
    )
    serialized = report.model_dump(mode="json")
    without_basis = dict(serialized)
    without_basis.pop("parts_source_comparison_basis")
    with pytest.raises(ValidationError, match="require a source comparison basis"):
        SupplierAnalysisReport.model_validate_json(json.dumps(without_basis), strict=True)

    source_basis = serialized["parts_source_comparison_basis"]
    basis = source_basis["comparison"]
    current_source_paths = set(source_basis["current_project_source_hashes"])
    expected_path = next(
        path for path in basis["expected_hashes"] if path not in current_source_paths
    )
    basis["observed_hashes"][expected_path] = "f" * 64

    with pytest.raises(ValidationError, match="freshness result must replay"):
        SupplierAnalysisReport.model_validate_json(json.dumps(serialized), strict=True)


def test_v3_one_sided_offer_is_never_serialized_as_added_or_removed(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    snapshot = read_model(after, SourcingSnapshot)
    write_model(
        after,
        snapshot.model_copy(
            update={
                "offers": tuple(item for item in snapshot.offers if item.supplier != "Supplier-A")
            }
        ),
    )

    report = compare_supplier_snapshots(
        root,
        "controller",
        parts,
        before,
        after,
        date(2026, 10, 30),
        20,
        Path("build/supplier-analysis/no-record-after"),
    )

    supplier_a = next(item for item in report.offers if item.supplier == "Supplier-A")
    assert supplier_a.before is not None
    assert supplier_a.after is None
    assert supplier_a.change == "NOT_RECORDED_AFTER"

    serialized = report.model_dump(mode="json")
    next(item for item in serialized["offers"] if item["supplier"] == "Supplier-A")["change"] = (
        "REMOVED"
    )
    with pytest.raises(ValidationError, match="supplier comparison state must match"):
        SupplierAnalysisReport.model_validate_json(json.dumps(serialized))


def test_snapshot_change_during_render_leaves_no_partial_receipt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    parts, before, after, _ = supplier_inputs(root)
    original_render = supplier_analysis_service.render_supplier_analysis

    def mutate_then_render(report: SupplierAnalysisReport) -> str:
        after.write_bytes(after.read_bytes() + b"\n")
        return original_render(report)

    monkeypatch.setattr(
        supplier_analysis_service,
        "render_supplier_analysis",
        mutate_then_render,
    )
    relative_output = Path("build/supplier-analysis/stale-during-render")
    output = root / relative_output
    with pytest.raises(ValueError, match="changed during receipt publication"):
        compare_supplier_snapshots(
            root,
            "controller",
            parts,
            before,
            after,
            date(2026, 10, 30),
            3,
            relative_output,
        )

    assert not output.exists()
    assert not tuple(output.parent.glob(f".{output.name}.*"))


class _SupplierParity(McpParityHarness):
    async def _case_test_cli_mcp_supplier_analysis_parity(self) -> None:
        parts, before, after, _ = supplier_inputs(self.root)
        cli = await self.cli(
            "kicad_tooling.supplier_analysis",
            SupplierAnalysisReport,
            "--project",
            "controller",
            "--parts-receipt",
            str(parts),
            "--before",
            str(before),
            "--after",
            str(after),
            "--as-of",
            "2026-10-30",
            "--max-age-days",
            "3",
            "--output",
            "build/supplier-analysis/cli",
        )
        arguments = {
            "project_id": "controller",
            "view_id": "mcp",
            "parts_receipt": parts.relative_to(self.root).as_posix(),
            "before": before.relative_to(self.root).as_posix(),
            "after": after.relative_to(self.root).as_posix(),
            "as_of": "2026-10-30",
            "max_age_days": 3,
        }
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue((await client.call_tool("compare_supplier_offers", arguments)).is_error)
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(
                client, "compare_supplier_offers", SupplierAnalysisReport, arguments
            )
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )


@pytest.mark.parity_lint
def test_cli_mcp_supplier_analysis_parity() -> None:
    run_mcp_parity(_SupplierParity, "_case_test_cli_mcp_supplier_analysis_parity")
