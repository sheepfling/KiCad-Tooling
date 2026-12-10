"""Source-bound publication behavior for project review overviews."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo import review_overview
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.review_overview_models import ReviewOverviewReport
from tests.synthetic_design_lint_project import synthetic_design_lint_project

pytestmark = pytest.mark.evidence_lint


def test_changed_project_during_render_leaves_no_overview_receipt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root, _ = synthetic_design_lint_project(tmp_path, DesignLintPolicy())
    source = root / "projects/controller/kicad/controller.kicad_sch"
    output = Path("build/review-overview/source-mutated-during-render")

    def mutate_source_during_render(_root: Path, _report: ReviewOverviewReport) -> str:
        source.write_bytes(source.read_bytes() + b"changed during render\n")
        return "<!doctype html><title>review overview</title>"

    monkeypatch.setattr(review_overview, "render_review_overview", mutate_source_during_render)

    with pytest.raises(ValueError, match="Project source or configuration changed"):
        review_overview.build_review_overview(root, "controller", output=output)

    receipt = root / output
    assert not receipt.exists()
    assert not tuple(receipt.parent.glob(f".{receipt.name}.*"))
