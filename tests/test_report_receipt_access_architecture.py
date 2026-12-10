"""Guard the shared report receipt owner and compatibility boundary."""

from __future__ import annotations

import ast
from dataclasses import fields
from pathlib import Path
from typing import get_args, get_origin, get_type_hints

import pytest

from kicad_tooling.hwrepo import review_overview_evidence
from kicad_tooling.hwrepo.measured_series_receipts import read_measured_receipt
from kicad_tooling.hwrepo.parts_receipts import read_parts_receipt
from kicad_tooling.hwrepo.report_receipt_access import (
    LoadedReportReceipt,
    ReportReceiptDirectoryBinding,
    ReportReceiptDirectoryStatus,
    bind_report_receipt_directory,
    selected_report_receipt_path,
)
from kicad_tooling.hwrepo.review_overview_evidence import read_receipt, recorded_directory
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = pytest.mark.architecture


def _imports(path: Path) -> tuple[ast.ImportFrom, ...]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return tuple(node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom))


def test_report_receipt_is_a_frozen_named_record_with_a_bounded_owner() -> None:
    owner = REPO_ROOT / "kicad_tooling/hwrepo/report_receipt_access.py"
    assert tuple(field.name for field in fields(LoadedReportReceipt)) == (
        "path",
        "report",
        "sha256",
    )
    assert LoadedReportReceipt.__module__ == "kicad_tooling.hwrepo.report_receipt_access"
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES


def test_receipt_readers_return_the_shared_named_record() -> None:
    for reader in (read_parts_receipt, read_measured_receipt):
        result_type = get_type_hints(reader)["return"]
        assert get_origin(result_type) is LoadedReportReceipt
        assert get_args(result_type)


def test_production_consumers_do_not_import_the_legacy_tuple_reader() -> None:
    production = REPO_ROOT / "kicad_tooling"
    legacy_owner = production / "hwrepo/review_overview_evidence.py"
    violations: list[str] = []
    for path in production.rglob("*.py"):
        if path == legacy_owner:
            continue
        for node in _imports(path):
            if (
                node.module is not None
                and node.module.endswith("review_overview_evidence")
                and any(alias.name == "read_receipt" for alias in node.names)
            ):
                violations.append(path.relative_to(REPO_ROOT).as_posix())
    assert not violations
    assert read_receipt.__module__ == "kicad_tooling.hwrepo.review_overview_evidence"


def test_report_receipt_path_selection_has_a_shared_owner() -> None:
    package = REPO_ROOT / "kicad_tooling/hwrepo"
    owner = package / "report_receipt_access.py"
    assert selected_report_receipt_path.__module__ == ("kicad_tooling.hwrepo.report_receipt_access")
    assert review_overview_evidence.selected_receipt is selected_report_receipt_path

    consumers = {
        "assembly_review.py",
        "board_variant_compare.py",
        "cross_probe_admission.py",
        "cross_probe_variant.py",
        "import_review.py",
        "measured_series_receipts.py",
        "product_revision_bom.py",
        "review_handoff.py",
        "review_overview.py",
        "review_overview_receipts.py",
        "review_overview_simulation_receipt.py",
        "variant_parts_review.py",
        "verification_history_evidence.py",
        "verification_history_readiness.py",
        "verification_history_verification.py",
    }
    observed: set[str] = set()
    for path in (REPO_ROOT / "kicad_tooling/hwrepo").glob("*.py"):
        if path == package / "review_overview_evidence.py":
            continue
        for node in _imports(path):
            if node.module == "report_receipt_access" and any(
                alias.name == "selected_report_receipt_path" for alias in node.names
            ):
                observed.add(path.name)
    assert observed == consumers

    legacy_imports = []
    for path in (REPO_ROOT / "kicad_tooling").rglob("*.py"):
        if path == package / "review_overview_evidence.py":
            continue
        for node in _imports(path):
            if (
                node.module is not None
                and node.module.endswith("review_overview_evidence")
                and any(alias.name == "selected_receipt" for alias in node.names)
            ):
                legacy_imports.append(path.relative_to(REPO_ROOT).as_posix())
    assert not legacy_imports
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES


def test_report_receipt_directory_binding_has_explicit_typed_states() -> None:
    owner = REPO_ROOT / "kicad_tooling/hwrepo/report_receipt_access.py"
    assert bind_report_receipt_directory.__module__ == (
        "kicad_tooling.hwrepo.report_receipt_access"
    )
    assert tuple(field.name for field in fields(ReportReceiptDirectoryBinding)) == (
        "status",
        "recorded_value",
        "selected_directory",
        "resolved_directory",
    )
    hints = get_type_hints(ReportReceiptDirectoryBinding)
    assert hints["status"] is ReportReceiptDirectoryStatus
    assert hints["resolved_directory"] == Path | None
    assert ReportReceiptDirectoryBinding.__module__ == (
        "kicad_tooling.hwrepo.report_receipt_access"
    )

    consumers = {
        "assembly_review.py",
        "board_variant_compare.py",
        "cross_probe_admission.py",
        "import_review.py",
        "measured_series_receipts.py",
        "product_revision_bom.py",
        "review_handoff.py",
        "review_overview_receipts.py",
        "review_overview_simulation_receipt.py",
        "review_overview_verification.py",
        "variant_parts_review.py",
        "variant_parts_review_evidence.py",
        "verification_history_evidence.py",
        "verification_history_readiness.py",
    }
    package = REPO_ROOT / "kicad_tooling/hwrepo"
    observed_imports: set[str] = set()
    observed_calls: set[str] = set()
    invalid_result_uses: list[str] = []
    legacy_imports: list[str] = []
    for path in package.glob("*.py"):
        if path.name == "review_overview_evidence.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imports = _imports(path)
        for node in imports:
            names = {alias.name for alias in node.names}
            if node.module == "report_receipt_access" and (
                "bind_report_receipt_directory" in names
            ):
                observed_imports.add(path.name)
            if (
                node.module is not None
                and node.module.endswith("review_overview_evidence")
                and "recorded_directory" in names
            ):
                legacy_imports.append(path.relative_to(REPO_ROOT).as_posix())
        parents = {
            child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)
        }
        for node in ast.walk(tree):
            if (
                not isinstance(node, ast.Call)
                or not isinstance(node.func, ast.Name)
                or node.func.id != "bind_report_receipt_directory"
            ):
                continue
            observed_calls.add(path.name)
            parent = parents.get(node)
            if not isinstance(parent, ast.Attribute) or parent.attr != "matches":
                invalid_result_uses.append(path.relative_to(REPO_ROOT).as_posix())
    assert observed_imports == consumers
    assert observed_calls == consumers
    assert not invalid_result_uses
    assert not legacy_imports
    assert recorded_directory.__module__ == "kicad_tooling.hwrepo.review_overview_evidence"
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES


def test_retained_electrical_admission_uses_shared_receipt_capture() -> None:
    path = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence_admission.py"
    imports = _imports(path)
    imported_names = {
        (node.module, alias.name)
        for node in imports
        if node.module is not None
        for alias in node.names
    }
    assert any(
        module.endswith("report_receipt_access") and name == "read_report_receipt"
        for module, name in imported_names
    )


def test_retained_electrical_replay_composes_admission_and_artifact_owners() -> None:
    path = REPO_ROOT / "kicad_tooling/hwrepo/electrical_evidence.py"
    imports = _imports(path)
    imported_names = {
        (node.module, alias.name)
        for node in imports
        if node.module is not None
        for alias in node.names
    }
    assert any(
        module.endswith("electrical_artifact_access")
        and name in {"read_electrical_artifact", "read_electrical_artifact_model"}
        for module, name in imported_names
    )
