"""Source-bound publication regressions for standalone assembly-review receipts."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo import assembly_review as assembly_review_module
from kicad_tooling.hwrepo.assembly_review import (
    AssemblyReviewFreshnessEvidence,
    build_assembly_review,
)
from kicad_tooling.hwrepo.assembly_review_models import AssemblyReviewReport
from kicad_tooling.hwrepo.contracts import read_model
from tests.mcp_parity_support import parity_workspace
from tests.test_assembly_review import inputs

pytestmark = pytest.mark.template_checkout


def test_standalone_review_publishes_complete_final_receipt(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    receipt, contract = inputs(root, island)
    output = Path("build/assembly-review/staged-standalone")

    report = build_assembly_review(root, "controller", receipt, contract, output)

    directory = root / output
    assert report.output_directory == str(directory)
    assert read_model(directory / "assembly-review.json", AssemblyReviewReport) == report
    assert {path.name for path in directory.iterdir()} == {
        "assembly-review.json",
        "board.glb",
        "enclosure.glb",
        "index.html",
        "viewer-license.txt",
        "viewer.js",
    }
    assert not any(directory.parent.glob(f".{directory.name}.*"))


def test_late_contract_change_removes_standalone_receipt_and_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    receipt, contract = inputs(root, island)
    output = Path("build/assembly-review/late-contract")
    final_directory = root / output
    render = assembly_review_module.render_assembly_review

    def mutate_contract_after_render(
        report: AssemblyReviewReport,
        board: bytes,
        enclosure: bytes | None,
    ) -> str:
        page = render(report, board, enclosure)
        contract.write_bytes(contract.read_bytes() + b"\n")
        return page

    monkeypatch.setattr(
        assembly_review_module, "render_assembly_review", mutate_contract_after_render
    )
    with pytest.raises(ValueError, match="Selected 3D receipt or placement contract changed"):
        build_assembly_review(root, "controller", receipt, contract, output)

    assert not final_directory.exists()
    assert not any(final_directory.parent.glob(f".{final_directory.name}.*"))


def test_tampered_staged_artifact_is_rejected_before_review_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    receipt, contract = inputs(root, island)
    output = Path("build/assembly-review/tampered-stage")
    final_directory = root / output
    verify = AssemblyReviewFreshnessEvidence.verify

    def tamper_then_verify(evidence: AssemblyReviewFreshnessEvidence) -> None:
        staged_file = evidence.publication.staging_directory / "viewer.js"
        staged_file.write_bytes(staged_file.read_bytes() + b"tampered")
        verify(evidence)

    monkeypatch.setattr(AssemblyReviewFreshnessEvidence, "verify", tamper_then_verify)
    with pytest.raises(ValueError, match="Assembly review staged artifact changed: viewer.js"):
        build_assembly_review(root, "controller", receipt, contract, output)

    assert not final_directory.exists()
    assert not any(final_directory.parent.glob(f".{final_directory.name}.*"))
