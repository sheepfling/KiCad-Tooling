"""Behavior checks for source-bound report receipt captures."""

from __future__ import annotations

import hashlib
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest
from pydantic import BaseModel

from kicad_tooling.hwrepo.report_receipt_access import (
    ReportReceiptDirectoryStatus,
    bind_report_receipt_directory,
    read_report_receipt,
    selected_report_receipt_path,
)
from kicad_tooling.hwrepo.review_overview_evidence import read_receipt, recorded_directory


class ExampleReceipt(BaseModel):
    status: str
    count: int


def test_receipt_binds_validated_report_to_exact_file_bytes(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    source_bytes = b'{ "status": "PASS", "count": 3 }\n'
    path.write_bytes(source_bytes)

    receipt = read_report_receipt(path, ExampleReceipt)

    assert receipt.path == path
    assert receipt.report == ExampleReceipt(status="PASS", count=3)
    assert receipt.sha256 == hashlib.sha256(source_bytes).hexdigest()
    field_name = "sha256"
    with pytest.raises(FrozenInstanceError):
        setattr(receipt, field_name, "0" * 64)


def test_legacy_reader_keeps_its_positional_pair_contract(tmp_path: Path) -> None:
    path = tmp_path / "report.json"
    source_bytes = b'{"status":"PASS","count":3}\n'
    path.write_bytes(source_bytes)

    report, checksum = read_receipt(path, ExampleReceipt)

    assert report == ExampleReceipt(status="PASS", count=3)
    assert checksum == hashlib.sha256(source_bytes).hexdigest()


def test_selected_report_receipt_path_keeps_missing_directory_receipts_in_scope(
    tmp_path: Path,
) -> None:
    root = tmp_path / "checkout"
    receipt_directory = root / "build/history/run-7"
    receipt_directory.mkdir(parents=True)

    selected = selected_report_receipt_path(root, Path("build/history/run-7"), "overview.json")

    assert selected == receipt_directory / "overview.json"
    assert not selected.exists()


def test_selected_report_receipt_path_rejects_source_and_external_paths(tmp_path: Path) -> None:
    root = tmp_path / "checkout"
    root.mkdir()

    with pytest.raises(ValueError, match="Artifacts must be under"):
        selected_report_receipt_path(root, Path("projects/demo/report.json"), "report.json")

    with pytest.raises(ValueError, match="inside this project checkout"):
        selected_report_receipt_path(root, tmp_path / "outside/report.json", "report.json")


@pytest.mark.parametrize("absolute", (False, True))
def test_report_receipt_directory_binding_matches_selected_path(
    tmp_path: Path, absolute: bool
) -> None:
    root = tmp_path / "checkout"
    selected = root / "build" / "history" / "run-7"
    recorded = selected if absolute else Path("build/history/run-7")

    result = bind_report_receipt_directory(root, str(recorded), selected)

    assert result.status is ReportReceiptDirectoryStatus.MATCHED
    assert result.recorded_value == str(recorded)
    assert result.selected_directory == selected
    assert result.resolved_directory == selected
    assert result.matches
    assert recorded_directory(root, str(recorded), selected)


def test_report_receipt_directory_binding_distinguishes_other_safe_location(
    tmp_path: Path,
) -> None:
    root = tmp_path / "checkout"
    selected = root / "build" / "history" / "run-7"

    result = bind_report_receipt_directory(root, "build/history/run-8", selected)

    assert result.status is ReportReceiptDirectoryStatus.DIFFERENT
    assert result.resolved_directory == root / "build" / "history" / "run-8"
    assert not result.matches


@pytest.mark.parametrize("recorded", ("projects/demo", "../outside", ""))
def test_report_receipt_directory_binding_marks_unaccepted_path_invalid(
    tmp_path: Path, recorded: str
) -> None:
    root = tmp_path / "checkout"
    selected = root / "build" / "history" / "run-7"

    result = bind_report_receipt_directory(root, recorded, selected)

    assert result.status is ReportReceiptDirectoryStatus.INVALID
    assert result.resolved_directory is None
    assert not result.matches
    assert not recorded_directory(root, recorded, selected)
