"""Temperature review honors exact source, units, conditions, and authored limits."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo import thermal_review as thermal_review_module
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.measured_series import import_measured_series
from kicad_tooling.hwrepo.thermal_review import build_thermal_review
from kicad_tooling.hwrepo.thermal_review_models import (
    TemperatureCapture,
    TemperatureLimit,
    TemperatureRequirement,
    ThermalReviewReport,
)
from tests.mcp_parity_support import McpParityHarness, parity_workspace, run_mcp_parity

pytestmark = pytest.mark.template_checkout


def _inputs(root: Path, island: Path) -> tuple[Path, Path, Path, Path]:
    source = island / "docs/thermal.csv"
    source.write_text(
        "time,temp_case\n0,23.0\n0.5,40.0\n1,47.5\n",
        encoding="utf-8",
    )
    measured = import_measured_series(
        root,
        "controller",
        source,
        "time",
        "s",
        ("temp_case=degC",),
        Path("build/measured-series/thermal-review"),
    )
    capture = island / "docs/thermal-capture.json"
    write_model(
        capture,
        TemperatureCapture(
            project_id="controller",
            test_id="regulator-load",
            source_csv=source.relative_to(root).as_posix(),
            source_sha256=digest(source),
            channel="temp_case",
            unit="degC",
            conditions={"load": "300 mA", "ambient": "25 degC", "location": "U1 case"},
            captured_at="2026-11-11T10:00:00Z",
            instrument="Synthetic thermocouple logger",
            recorded_origin="bench",
        ),
    )
    requirement = island / "docs/thermal-requirement.json"
    write_model(
        requirement,
        TemperatureRequirement(
            project_id="controller",
            test_id="regulator-load",
            channel="temp_case",
            unit="degC",
            conditions={"load": "300 mA", "ambient": "25 degC", "location": "U1 case"},
            limit=TemperatureLimit(minimum_deg_c=Decimal(0), maximum_deg_c=Decimal("47.5")),
            basis="Synthetic project thermal test requirement",
        ),
    )
    return Path(measured.output_directory) / "measured-series.json", capture, requirement, source


def _review(
    root: Path,
    measured: Path,
    capture: Path,
    requirement: Path | None,
    name: str,
) -> ThermalReviewReport:
    return build_thermal_review(
        root,
        "controller",
        measured,
        capture,
        requirement,
        Path("build/thermal-review") / name,
    )


def test_temperature_limit_pass_and_failure_keep_exact_samples(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    measured, capture, requirement, _ = _inputs(root, island)
    passed = _review(root, measured, capture, requirement, "pass")
    assert passed.status == "PASS" and passed.violation_count == 0
    assert passed.observed_min_deg_c == Decimal("23.0")
    assert passed.observed_max_deg_c == Decimal("47.5")
    assert passed.measured_unit == "degC" and passed.source_current
    assert passed.source_freshness is not None
    assert passed.source_freshness.status == "CURRENT"
    legacy_payload = passed.model_dump(mode="python")
    legacy_payload["schema_version"] = "1"
    legacy_payload.pop("source_freshness")
    legacy = ThermalReviewReport.model_validate(legacy_payload)
    assert legacy.source_freshness is None
    assert legacy.source_freshness_label == "CURRENT"
    assert not passed.build_authorized
    directory = Path(passed.output_directory)
    assert read_model(directory / "thermal-review.json", ThermalReviewReport) == passed
    assert (directory / "capture.json").read_bytes() == capture.read_bytes()
    assert (directory / "requirement.json").read_bytes() == requirement.read_bytes()
    html = (directory / "index.html").read_text(encoding="utf-8")
    assert "Temperature over time" in html and "Authored Maximum: 47.5 degC" in html
    assert "declared origin: bench" in html
    for name, checksum in passed.artifacts_sha256.items():
        assert digest(directory / name) == checksum

    authored = read_model(requirement, TemperatureRequirement)
    write_model(
        requirement,
        authored.model_copy(
            update={"limit": TemperatureLimit(minimum_deg_c=Decimal(0), maximum_deg_c=Decimal(45))}
        ),
    )
    failed = _review(root, measured, capture, requirement, "fail")
    assert failed.status == "FAIL" and failed.violation_count == 1
    assert failed.first_violation is not None
    assert failed.first_violation.sample_index == 2
    assert failed.first_violation.temperature_deg_c == Decimal("47.5")


def test_temperature_review_keeps_missing_mismatched_and_stale_states(tmp_path: Path) -> None:
    root, island, _ = parity_workspace(tmp_path)
    measured, capture, requirement, source = _inputs(root, island)
    assert (
        _review(root, measured, capture, island / "docs/absent.json", "missing").status
        == "NO_LIMIT"
    )
    not_selected = _review(root, measured, capture, None, "not-selected")
    assert not_selected.requirement_state == "NOT_SELECTED"

    authored = read_model(requirement, TemperatureRequirement)
    write_model(requirement, authored.model_copy(update={"unit": "C"}))
    assert _review(root, measured, capture, requirement, "unit").status == "UNIT_MISMATCH"
    write_model(
        requirement,
        authored.model_copy(update={"conditions": {"load": "500 mA", "ambient": "25 degC"}}),
    )
    assert (
        _review(root, measured, capture, requirement, "conditions").status == "CONDITION_MISMATCH"
    )
    write_model(requirement, authored.model_copy(update={"kind": "signal_integrity"}))
    unsupported_requirement = _review(root, measured, capture, requirement, "requirement-kind")
    assert unsupported_requirement.status == "NO_LIMIT"
    assert (
        Path(unsupported_requirement.output_directory) / "requirement.json"
    ).read_bytes() == requirement.read_bytes()
    write_model(requirement, authored)

    context = read_model(capture, TemperatureCapture)
    write_model(capture, context.model_copy(update={"kind": "junction_estimate"}))
    assert _review(root, measured, capture, requirement, "capture-kind").status == "UNSUPPORTED"
    write_model(capture, context)

    source.write_text("time,temp_case\n0,24.0\n1,48.0\n", encoding="utf-8")
    stale = _review(root, measured, capture, requirement, "stale")
    assert stale.status == "STALE" and not stale.source_current
    assert stale.source_freshness is not None
    assert stale.source_freshness.status == "CHANGED"
    assert stale.source_freshness.reason == "SOURCE_BYTES_CHANGED"
    assert stale.violation_count == 0
    page = (Path(stale.output_directory) / "index.html").read_text(encoding="utf-8")
    assert "CHANGED" in page and "SOURCE_BYTES_CHANGED" in page


def test_late_requirement_change_removes_thermal_receipt_and_stage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    measured, capture, requirement, _ = _inputs(root, island)
    output = root / "build/thermal-review/late-requirement"
    render = thermal_review_module.render_thermal_review

    def change_requirement_after_render(
        report: ThermalReviewReport, plot: str, retained: bool
    ) -> str:
        page = render(report, plot, retained)
        authored = read_model(requirement, TemperatureRequirement)
        write_model(requirement, authored.model_copy(update={"basis": "Edited during export"}))
        return page

    monkeypatch.setattr(
        thermal_review_module, "render_thermal_review", change_requirement_after_render
    )
    with pytest.raises(ValueError, match="Thermal source or selected evidence changed"):
        build_thermal_review(
            root,
            "controller",
            measured,
            capture,
            requirement,
            Path("build/thermal-review/late-requirement"),
        )

    assert not output.exists()
    assert not any(output.parent.glob(f".{output.name}.*"))


def test_tampered_staged_thermal_page_is_not_published(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, island, _ = parity_workspace(tmp_path)
    measured, capture, requirement, _ = _inputs(root, island)
    output = root / "build/thermal-review/tampered-page"
    write_report = thermal_review_module.write_model

    def write_report_then_tamper(path: Path, report: object) -> None:
        write_report(path, report)
        if path.name == "thermal-review.json":
            page = path.parent / "index.html"
            page.write_text(page.read_text(encoding="utf-8") + "tampered", encoding="utf-8")

    monkeypatch.setattr(thermal_review_module, "write_model", write_report_then_tamper)
    with pytest.raises(
        ValueError, match="Thermal staged artifact changed during export: index.html"
    ):
        build_thermal_review(
            root,
            "controller",
            measured,
            capture,
            requirement,
            Path("build/thermal-review/tampered-page"),
        )

    assert not output.exists()
    assert not any(output.parent.glob(f".{output.name}.*"))


class _ThermalParity(McpParityHarness):
    async def _case_test_cli_mcp_thermal_review_parity(self) -> None:
        measured, capture, requirement, _ = _inputs(self.root, self.island)
        cli = await self.cli(
            "kicad_tooling.thermal_review",
            ThermalReviewReport,
            "--project",
            "controller",
            "--measured-receipt",
            str(measured),
            "--capture",
            str(capture),
            "--requirement",
            str(requirement),
            "--output",
            "build/thermal-review/cli",
        )
        arguments = {
            "project_id": "controller",
            "view_id": "mcp",
            "measured_receipt": measured.relative_to(self.root).as_posix(),
            "capture": capture.relative_to(self.root).as_posix(),
            "requirement": requirement.relative_to(self.root).as_posix(),
        }
        async with Client(create_server(self.root), mode="legacy") as client:
            self.assertTrue((await client.call_tool("export_thermal_review", arguments)).is_error)
        async with Client(create_server(self.root, allow_exports=True), mode="legacy") as client:
            mcp = await self.call(client, "export_thermal_review", ThermalReviewReport, arguments)
        self.receipt_equal(cli, mcp, "output_directory")
        self.assertEqual(
            (Path(cli.output_directory) / "index.html").read_bytes(),
            (Path(mcp.output_directory) / "index.html").read_bytes(),
        )


@pytest.mark.parity_lint
def test_cli_mcp_thermal_review_parity() -> None:
    run_mcp_parity(_ThermalParity, "_case_test_cli_mcp_thermal_review_parity")
