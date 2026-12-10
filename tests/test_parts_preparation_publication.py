"""Staged publication guarantees for the local purchasing review."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo import parts_workflow
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.parts_assistant import Assistant
from kicad_tooling.hwrepo.parts_operation_models import PartsPreparationRequest
from kicad_tooling.hwrepo.parts_receipts import PartsOutputManifest
from kicad_tooling.hwrepo.parts_workflow import planned_receipt, prepare_request
from kicad_tooling.hwrepo.purchasing_models import PurchasingPreferences, PurchasingReport
from tests.test_parts_workflow import FixtureRunner, PartsWorkflowTests

pytestmark = pytest.mark.architecture


@pytest.fixture
def workflow() -> Iterator[PartsWorkflowTests]:
    """Reuse the existing source-bound project builder for publication tests."""
    case = PartsWorkflowTests(
        "test_native_metadata_review_preserves_source_and_authority_boundaries"
    )
    case.setUp()
    try:
        yield case
    finally:
        case.doCleanups()


def test_late_preference_drift_blocks_plan_and_keeps_native_diagnostics(
    workflow: PartsWorkflowTests,
) -> None:
    preferences_path = workflow.island / "docs/purchasing.json"
    preferences = PurchasingPreferences(boards=4)
    write_model(preferences_path, preferences)
    output = planned_receipt(
        workflow.root, workflow.project_id, Path("build/parts/order-review-late")
    )
    request = PartsPreparationRequest(
        project_id=workflow.project_id,
        output=output,
        native_summary=workflow.native,
    )
    original_render = parts_workflow.render_html
    changed = False

    def mutate_after_render(report: PurchasingReport) -> str:
        nonlocal changed
        page = original_render(report)
        if not changed:
            changed = True
            write_model(preferences_path, preferences.model_copy(update={"boards": 5}))
        return page

    with patch.object(parts_workflow, "render_html", side_effect=mutate_after_render):
        report = prepare_request(workflow.root, request)

    receipt = Path(report.receipt_dir)
    assert report.status == "BLOCKED"
    assert report.plan is None
    assert report.artifacts == ()
    assert report.native_status == "FAIL"
    assert report.evidence is not None and report.evidence.status == "READY_FOR_REVIEW"
    assert (receipt / "netlist.xml").is_file()
    assert not (receipt / "bom.csv").exists()
    assert not (receipt / "digikey.csv").exists()
    assert read_model(receipt / "report.json", PurchasingReport) == report
    manifest = read_model(receipt / "parts-artifacts.json", PartsOutputManifest)
    assert set(manifest.artifacts_sha256) == {"index.html", "report.txt"}
    assert list(receipt.parent.glob(".order-review-late.*")) == []


def test_staged_page_tampering_removes_the_reserved_receipt(
    workflow: PartsWorkflowTests,
) -> None:
    output = planned_receipt(
        workflow.root, workflow.project_id, Path("build/parts/order-review-tampered")
    )
    request = PartsPreparationRequest(
        project_id=workflow.project_id,
        output=output,
        native_summary=workflow.native,
    )
    with (
        patch.object(parts_workflow, "render_html", return_value="<tampered>"),
        pytest.raises(ValueError, match="page differs"),
    ):
        prepare_request(workflow.root, request)

    assert not output.exists()
    assert list(output.parent.glob(".order-review-tampered.*")) == []


def test_local_assistant_prepares_and_retains_one_staged_order_review(
    workflow: PartsWorkflowTests,
) -> None:
    assistant = Assistant(workflow.root, workflow.project_id, FixtureRunner())

    report = assistant.prepare_order(PurchasingPreferences(boards=3))

    receipt = Path(report.receipt_dir)
    assert report.status == "READY_FOR_ORDER_REVIEW"
    assert assistant.order == report
    assert (receipt / "report.json").is_file()
    assert (receipt / "index.html").is_file()
    assert set(assistant.downloads) == {"bom.csv", "digikey.csv"}
