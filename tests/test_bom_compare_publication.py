"""Source-bound publication regressions for saved BOM comparisons."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import bom_compare as bom_compare_module
from kicad_tooling.hwrepo.bom_compare import (
    BomComparisonFreshnessEvidence,
    compare_bom,
)
from kicad_tooling.hwrepo.bom_compare_models import BomComparisonReport
from kicad_tooling.hwrepo.contracts import read_model
from tests.mcp_parity_support import parity_workspace
from tests.test_bom_compare import save_parts

pytestmark = pytest.mark.template_checkout


def test_comparison_publishes_exact_historical_receipt_inventory(tmp_path: Path) -> None:
    root, _, _ = parity_workspace(tmp_path)
    before = save_parts(root, "before", later=False)
    after = save_parts(root, "after", later=True, changed_scope=True)
    output = Path("build/bom-comparison/staged")

    report = compare_bom(root, "controller", before, after, output)

    directory = root / output
    assert report.output_directory == str(directory)
    assert read_model(directory / "comparison.json", BomComparisonReport) == report
    assert {path.name for path in directory.iterdir()} == {"comparison.json", "index.html"}
    assert report.artifacts_sha256 == {
        "index.html": hashlib.sha256((directory / "index.html").read_bytes()).hexdigest()
    }
    assert not any(directory.parent.glob(f".{directory.name}.*"))
    with pytest.raises(TypeError):
        report.before_source_hashes["new.kicad_sch"] = "d" * 64  # type: ignore[index]


def test_late_saved_receipt_change_removes_final_and_staging_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    before = save_parts(root, "before", later=False)
    after = save_parts(root, "after", later=True)
    output = Path("build/bom-comparison/late-input")
    final_directory = root / output
    render = bom_compare_module._html  # pyright: ignore[reportPrivateUsage]

    def mutate_receipt_after_render(report: BomComparisonReport) -> str:
        page = render(report)
        before.write_bytes(before.read_bytes() + b"\n")
        return page

    monkeypatch.setattr(bom_compare_module, "_html", mutate_receipt_after_render)
    with pytest.raises(ValueError, match="Selected before parts receipt changed"):
        compare_bom(root, "controller", before, after, output)

    assert not final_directory.exists()
    assert not any(final_directory.parent.glob(f".{final_directory.name}.*"))


def test_staged_page_tampering_is_rejected_before_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    before = save_parts(root, "before", later=False)
    after = save_parts(root, "after", later=True)
    output = Path("build/bom-comparison/tampered-stage")
    final_directory = root / output
    verify = BomComparisonFreshnessEvidence.verify

    def tamper_then_verify(evidence: BomComparisonFreshnessEvidence) -> None:
        staged_page = evidence.publication.staging_directory / "index.html"
        staged_page.write_bytes(staged_page.read_bytes() + b"tampered")
        verify(evidence)

    monkeypatch.setattr(BomComparisonFreshnessEvidence, "verify", tamper_then_verify)
    with pytest.raises(ValueError, match="BOM comparison staged page changed"):
        compare_bom(root, "controller", before, after, output)

    assert not final_directory.exists()
    assert not any(final_directory.parent.glob(f".{final_directory.name}.*"))
