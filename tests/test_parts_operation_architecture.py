"""Keep CLI and MCP purchasing preparation on one typed application operation."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType
from typing import get_type_hints

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import (
    part_picker_publication,
    parts_preparation_publication,
    parts_workflow,
)
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import PurchasingReport
from kicad_tooling.hwrepo.parts_operation_models import PartsPreparationRequest
from kicad_tooling.hwrepo.source_bound_receipt_publication import StagedReceiptDirectory
from kicad_tooling.hwrepo.source_state_models import PathDigestInventory

pytestmark = pytest.mark.architecture

REPOSITORY_ROOT = Path(__file__).parents[1]
PACKAGE = REPOSITORY_ROOT / "kicad_tooling"


def test_parts_preparation_request_is_strict_and_domain_owned() -> None:
    path = PACKAGE / "hwrepo/parts_operation_models.py"
    assert len(path.read_text(encoding="utf-8").splitlines()) < 500
    assert set(PartsPreparationRequest.model_fields) == {
        "project_id",
        "output",
        "native_summary",
        "requested_preferences",
        "boards",
        "spare_percent",
        "spare_minimum",
        "cli",
        "runner_mode",
    }
    with pytest.raises(ValidationError):
        PartsPreparationRequest(
            project_id="controller",
            output=Path("build/parts/review"),
            opaque_options={"output": "outside"},
        )
    for values in (
        {"boards": 0},
        {"spare_percent": 101},
        {"spare_minimum": -1},
    ):
        with pytest.raises(ValidationError):
            PartsPreparationRequest(
                project_id="controller",
                output=Path("build/parts/review"),
                **values,
            )


def test_typed_operation_delegates_to_the_shared_staged_publisher(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path.resolve()
    output = root / "build/parts/review"
    native_summary = root / "build/native/controller/summary.json"
    preferences = root / "projects/controller/docs/purchasing.json"
    request = PartsPreparationRequest(
        project_id="controller",
        output=output,
        native_summary=native_summary,
        requested_preferences=preferences,
        boards=5,
        spare_percent=10,
        spare_minimum=2,
        runner_mode="local",
        cli="kicad-cli",
    )
    delegated: list[
        tuple[
            Path,
            PartsPreparationRequest,
            parts_preparation_publication.PartsPreparationOperations,
            object,
        ]
    ] = []
    selected_runner = object()
    report = PurchasingReport(
        project_id="controller",
        status="BLOCKED",
        receipt_dir=str(output),
        issues=("synthetic architecture seam",),
    )

    monkeypatch.setattr(
        parts_workflow.netlist_runner_selection,
        "select_netlist_runner",
        lambda runner_mode, cli: selected_runner,
    )
    monkeypatch.setattr(
        parts_workflow,
        "publish_parts_order_review",
        lambda actual_root, actual_request, operations, *, runner: (
            delegated.append((actual_root, actual_request, operations, runner)),
            report,
        )[1],
    )

    result = parts_workflow.prepare_request(root, request)

    assert result is report
    assert len(delegated) == 1
    actual_root, actual_request, operations, actual_runner = delegated[0]
    assert (actual_root, actual_request, actual_runner) == (root, request, selected_runner)
    assert operations.planned_receipt is parts_workflow.planned_receipt
    assert operations.input_hashes is parts_workflow.input_hashes
    assert operations.prepare is parts_workflow.prepare
    assert operations.save_report is parts_workflow.save_report
    assert operations.text_report is parts_workflow.text_report


def test_local_assistant_uses_the_typed_parts_operation() -> None:
    source = (PACKAGE / "hwrepo/parts_assistant.py").read_text(encoding="utf-8")

    assert "PartsPreparationRequest" in source
    assert "prepare_request(" in source
    assert "save_report(" not in source


def test_parts_order_review_owner_publishes_one_bounded_typed_receipt() -> None:
    path = PACKAGE / "hwrepo/parts_preparation_publication.py"
    source = path.read_text(encoding="utf-8")

    assert len(source.splitlines()) < 500
    assert "PartsPreparationOperations" in source
    assert "PartsPreparationFreshnessEvidence" in source
    assert "staged_source_bound_receipt_from_factory" in source
    assert "_verify_projection" in source
    assert "_verify_serialization" in source


def test_parts_receipt_capture_uses_the_shared_path_digest_inventory() -> None:
    owners = (
        (
            parts_preparation_publication.PartsPreparationFreshnessEvidence,
            parts_preparation_publication.PartsPreparationFreshnessEvidence._capture_assets,
            parts_preparation_publication._empty_digests,
        ),
        (
            part_picker_publication.PartPickerFreshnessEvidence,
            part_picker_publication._captured_assets,
            part_picker_publication._empty_artifact_inventory,
        ),
    )

    for owner, capture, empty_inventory in owners:
        assert get_type_hints(owner, include_extras=True)["captured_assets"] == PathDigestInventory
        assert get_type_hints(capture, include_extras=True)["return"] == PathDigestInventory
        assert get_type_hints(empty_inventory, include_extras=True)["return"] == PathDigestInventory
        inventory = empty_inventory()
        assert isinstance(inventory, MappingProxyType)
        with pytest.raises(TypeError):
            inventory["netlist.xml"] = "0" * 64


def test_parts_receipt_capture_freezes_exact_staged_file_hashes(tmp_path: Path) -> None:
    report = PurchasingReport(
        project_id="demo",
        status="BLOCKED",
        receipt_dir=str(tmp_path / "receipt"),
        issues=("synthetic blocked receipt",),
    )
    order_stage = tmp_path / "order-stage"
    order_stage.mkdir()
    order_netlist = order_stage / "netlist.xml"
    order_netlist.write_bytes(b"order review native capture")
    order_publication = StagedReceiptDirectory(tmp_path / "order-receipt", order_stage)
    request = PartsPreparationRequest(
        project_id="demo",
        output=tmp_path / "order-receipt",
    )
    operations = parts_preparation_publication.PartsPreparationOperations(
        planned_receipt=lambda _root, _project_id, output: output or tmp_path / "order-receipt",
        input_hashes=lambda _root, _project_id, _preferences: {},
        prepare=lambda *_args: report,
        save_report=lambda _path, _report: None,
        text_report=lambda _report: "",
    )
    order_evidence = parts_preparation_publication.PartsPreparationFreshnessEvidence(
        root=tmp_path,
        request=request,
        publication=order_publication,
        operations=operations,
    )
    order_assets = order_evidence._capture_assets(report)

    picker_stage = tmp_path / "picker-stage"
    picker_stage.mkdir()
    picker_netlist = picker_stage / "netlist.xml"
    picker_netlist.write_bytes(b"parts picker native capture")
    picker_publication = StagedReceiptDirectory(tmp_path / "picker-receipt", picker_stage)
    picker_report = part_picker_publication.PartPickerReport(
        project_id="demo",
        status="BLOCKED",
        receipt_dir=str(tmp_path / "picker-receipt"),
    )
    picker_assets = part_picker_publication._captured_assets(picker_publication, picker_report)

    for inventory, expected_digest in (
        (order_assets, digest(order_netlist)),
        (picker_assets, digest(picker_netlist)),
    ):
        assert dict(inventory) == {"netlist.xml": expected_digest}
        assert isinstance(inventory, MappingProxyType)
        with pytest.raises(TypeError):
            inventory["netlist.xml"] = "0" * 64


def test_cli_mcp_and_assistant_do_not_own_order_review_publication() -> None:
    for relative_path in (
        "parts.py",
        "hwrepo/mcp_parts.py",
        "hwrepo/parts_assistant.py",
    ):
        source = (PACKAGE / relative_path).read_text(encoding="utf-8")
        assert "parts_workflow.prepare(" not in source
        assert "parts_workflow.save_report(" not in source


def test_reviewed_selection_operation_owns_receipt_commit() -> None:
    publisher = (PACKAGE / "hwrepo/part_selection_publication.py").read_text(encoding="utf-8")
    operation = (PACKAGE / "hwrepo/part_picker.py").read_text(encoding="utf-8")

    assert "staged_part_selection_receipt" in operation
    assert "publish_receipt" in operation
    assert "publish_blocked_selection_report" in operation
    assert "save_selection" in publisher
    for relative_path in (
        "parts.py",
        "hwrepo/mcp_parts_extensions.py",
        "hwrepo/parts_assistant.py",
    ):
        source = (PACKAGE / relative_path).read_text(encoding="utf-8")
        assert "save_selection(" not in source


@pytest.mark.parametrize("relative_path", ("parts.py", "hwrepo/mcp_parts.py"))
def test_cli_and_mcp_use_the_shared_typed_operation(relative_path: str) -> None:
    source = (PACKAGE / relative_path).read_text(encoding="utf-8")

    assert "PartsPreparationRequest" in source
    assert "prepare_request" in source
    assert "parts_workflow.prepare(" not in source
