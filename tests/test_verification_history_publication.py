"""Verify source-bound history publication rejects stale input without a receipt."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo import verification_history
from kicad_tooling.hwrepo.verification_history import compare_verification_history
from kicad_tooling.hwrepo.verification_history_models import VerificationHistoryReport
from tests.mcp_parity_support import parity_workspace
from tests.verification_history_support import MANIFEST, verification_history_fixtures

pytestmark = pytest.mark.template_checkout


def test_history_source_change_during_render_leaves_no_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    baseline, candidate, _, _ = verification_history_fixtures(root)
    output = root / "build/verification-history/unstable"
    manifest_path = root / MANIFEST
    original_manifest = manifest_path.read_text(encoding="utf-8")
    render = verification_history.render_verification_history

    def mutate_project_source(project_root: Path, report: VerificationHistoryReport) -> str:
        html = render(project_root, report)
        manifest_path.write_text(original_manifest + "\n", encoding="utf-8")
        return html

    monkeypatch.setattr(
        verification_history,
        "render_verification_history",
        mutate_project_source,
    )

    with pytest.raises(ValueError, match="Current project source changed"):
        compare_verification_history(root, "controller", baseline, candidate, output=output)

    assert not output.exists()
    assert not tuple(output.parent.glob(f".{output.name}.*"))
