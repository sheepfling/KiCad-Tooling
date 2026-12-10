"""Expose receipt persistence failures without hiding source-operation status."""

from __future__ import annotations

import io
import sys
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from kicad_tooling.hwrepo.model_population import render_population_text
from kicad_tooling.hwrepo.three_d_models import ModelPopulationReport
from kicad_tooling.visualize import main


def test_apply_receipt_error_prints_source_result_and_returns_operational_error(
    tmp_path: Path,
) -> None:
    report = ModelPopulationReport(
        status="APPLIED",
        project_id="controller",
        run_directory=str(tmp_path / "build/diagnostics/apply"),
        receipt_error="disk full",
    )
    output = io.StringIO()
    arguments = [
        "kicad_tooling.visualize",
        "--root",
        str(tmp_path),
        "--project",
        "controller",
        "--map-models",
        "build/diagnostics/plan/locked-model-map.json",
        "--apply",
    ]

    with (
        patch.object(sys, "argv", arguments),
        patch("kicad_tooling.visualize.populate_models", return_value=report),
        redirect_stdout(output),
    ):
        result = main()

    assert result == 2
    assert "3D model population: APPLIED" in output.getvalue()
    assert "Source edits were applied" in output.getvalue()
    assert "Receipt finalization failed: disk full" in output.getvalue()


def test_unfinalized_plan_does_not_print_apply_next_command() -> None:
    report = ModelPopulationReport(
        status="PLAN",
        project_id="controller",
        run_directory="build/diagnostics/plan",
        locked_map="build/diagnostics/plan/locked-model-map.json",
        next_commands=("apply the locked model map",),
        receipt_error="run metadata commit failed",
    )

    text = render_population_text(report)

    assert "This PLAN is not finalized" in text
    assert "Next: apply the locked model map" not in text
