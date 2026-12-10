"""Exercise the design-lint command adapter in the pytest process."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from kicad_tooling.design_lint import main
from kicad_tooling.hwrepo.design_lint_reconciliation import MAX_BASELINE_REPORT_BYTES

pytestmark = pytest.mark.design_lint


@pytest.mark.parametrize(
    ("arguments", "output_format"),
    (
        (("--catalog", "--format", "json"), "json"),
        (("--catalog",), "text"),
    ),
    ids=("json-catalog", "text-catalog"),
)
def test_design_lint_catalog_entrypoint(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    arguments: tuple[str, ...],
    output_format: str,
) -> None:
    monkeypatch.setattr(sys, "argv", ["kicad-tooling-design-lint", *arguments])

    assert main() == 0
    output = capsys.readouterr().out
    if output_format == "json":
        assert json.loads(output)["schema_version"] == "3"
    else:
        assert output.startswith("Design-lint catalog:")


def test_design_lint_cli_rejects_oversized_baseline_before_inspection(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    baseline = tmp_path / "oversized-baseline.json"
    with baseline.open("wb") as stream:
        stream.truncate(MAX_BASELINE_REPORT_BYTES + 1)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "kicad-tooling-design-lint",
            "--root",
            str(tmp_path),
            "--project",
            "controller",
            "--native-summary",
            "missing-summary.json",
            "--baseline-report",
            baseline.name,
        ],
    )

    with pytest.raises(SystemExit, match="2"):
        main()

    assert "exceeds the 10 MiB input limit" in capsys.readouterr().err
