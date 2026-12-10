"""Source-bound publication regressions for nested assembly-clearance receipts."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo import assembly_clearance as assembly_clearance_module
from kicad_tooling.hwrepo.assembly_clearance import (
    AssemblyClearanceFreshnessEvidence,
    build_assembly_clearance,
)
from kicad_tooling.hwrepo.assembly_clearance_models import AssemblyClearanceReport
from kicad_tooling.hwrepo.assembly_review_models import AssemblyReviewReport
from kicad_tooling.hwrepo.contracts import read_model
from tests.mcp_parity_support import parity_workspace
from tests.test_assembly_clearance import _box, _contract
from tests.test_assembly_review import inputs

pytestmark = pytest.mark.template_checkout


def _case(root: Path, island: Path, name: str) -> tuple[Path, Path, Path, Path]:
    board_receipt, placement = inputs(root, island)
    clearance = _contract(root, island, placement, _box())
    output = Path("build/assembly-clearance") / name
    return board_receipt, placement, clearance, output


def test_nested_assembly_report_names_the_published_receipt_directory(
    tmp_path: Path,
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement, clearance, output = _case(root, island, "nested-final-path")
    report = build_assembly_clearance(
        root, "controller", board_receipt, placement, clearance, output
    )

    outer_directory = Path(report.output_directory)
    nested = read_model(outer_directory / "assembly/assembly-review.json", AssemblyReviewReport)
    assert nested.output_directory == str(outer_directory / "assembly")
    assert nested.output_directory.startswith(str(root / "build/assembly-clearance"))
    assert (
        read_model(outer_directory / "assembly-clearance.json", AssemblyClearanceReport) == report
    )


def test_late_clearance_contract_change_removes_nested_receipt_and_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement, clearance, output = _case(root, island, "late-contract")
    final_directory = root / output
    render = assembly_clearance_module.render_assembly_clearance

    def mutate_contract_after_render(report: AssemblyClearanceReport) -> str:
        page = render(report)
        clearance.write_bytes(clearance.read_bytes() + b"\n")
        return page

    monkeypatch.setattr(
        assembly_clearance_module,
        "render_assembly_clearance",
        mutate_contract_after_render,
    )
    with pytest.raises(ValueError, match="Placement or clearance contract changed during review"):
        build_assembly_clearance(root, "controller", board_receipt, placement, clearance, output)

    assert not final_directory.exists()
    assert not any(final_directory.parent.glob(f".{final_directory.name}.*"))
    assert not any(final_directory.parent.glob(".assembly-clearance-preparation-*"))


def test_tampered_nested_page_is_rejected_before_outer_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    board_receipt, placement, clearance, output = _case(root, island, "tampered-child")
    final_directory = root / output
    verify = AssemblyClearanceFreshnessEvidence.verify

    def tamper_then_verify(evidence: AssemblyClearanceFreshnessEvidence) -> None:
        page = evidence.publication.staging_directory / "assembly/index.html"
        page.write_bytes(page.read_bytes() + b"tampered")
        verify(evidence)

    monkeypatch.setattr(AssemblyClearanceFreshnessEvidence, "verify", tamper_then_verify)
    with pytest.raises(
        ValueError,
        match="Nested assembly artifact changed during clearance export: index.html",
    ):
        build_assembly_clearance(root, "controller", board_receipt, placement, clearance, output)

    assert not final_directory.exists()
    assert not any(final_directory.parent.glob(f".{final_directory.name}.*"))
    assert not any(final_directory.parent.glob(".assembly-clearance-preparation-*"))
