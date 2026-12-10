"""Source-mutation behavior for staged findings-view receipt publication."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.findings_view import build_findings_view
from kicad_tooling.hwrepo.findings_view_html import render_findings_view
from kicad_tooling.hwrepo.findings_view_models import FindingsViewReport
from tests.findings_view_support import prepare_findings_view_evidence

pytestmark = pytest.mark.template_checkout


def test_drawing_that_changes_during_export_leaves_no_receipt(tmp_path: Path) -> None:
    root, native = prepare_findings_view_evidence(tmp_path)

    def mutate(report: FindingsViewReport) -> str:
        (native.parent / "pcb.svg").write_text("changed during render", encoding="utf-8")
        return render_findings_view(report)

    output = root / "build/findings-view/interrupted"
    with (
        patch("kicad_tooling.hwrepo.findings_view.render_findings_view", side_effect=mutate),
        pytest.raises(ValueError, match="changed or is missing"),
    ):
        build_findings_view(root, "controller", native, output)
    assert not output.exists()
    assert not tuple(output.parent.glob(f".{output.name}.*"))


def test_report_digest_inventories_copy_and_freeze_input_maps(tmp_path: Path) -> None:
    root, native = prepare_findings_view_evidence(tmp_path)
    report = build_findings_view(root, "controller", native)
    source_hashes = dict(report.source_hashes)
    artifacts_sha256 = dict(report.artifacts_sha256)
    values = report.model_dump(mode="python")
    values["source_hashes"] = source_hashes
    values["artifacts_sha256"] = artifacts_sha256

    frozen = FindingsViewReport.model_validate(values)
    source_hashes.clear()
    artifacts_sha256.clear()

    assert frozen.source_hashes == report.source_hashes
    assert frozen.artifacts_sha256 == report.artifacts_sha256
