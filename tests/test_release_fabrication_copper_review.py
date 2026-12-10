"""Deterministic source-bound review of a bounded Gerber copper subset."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.exports import command_arguments, required_artifacts
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from kicad_tooling.hwrepo.release_fabrication_copper_review import (
    review_fabrication_copper_connectivity,
)
from kicad_tooling.hwrepo.release_report_models import ReleaseExportReport
from kicad_tooling.hwrepo.source_state_models import SourceState
from kicad_tooling.release import format_text

pytestmark = [pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review"


def _review(
    fcu: Path,
    bcu: Path,
    d356: Path,
    *,
    expected_layers: int = 2,
    version: str = "10.0.5",
    origin: Literal["absolute", "plot"] = "absolute",
    variant: str | None = None,
):
    return review_fabrication_copper_connectivity(
        (fcu, bcu),
        d356,
        kicad_version=version,
        coordinate_origin=origin,
        expected_copper_layer_count=expected_layers,
        assembly_variant=variant,
    )


def _copy_fixture(tmp_path: Path) -> tuple[Path, Path, Path]:
    fcu, bcu, d356 = (
        tmp_path / name for name in ("board-F_Cu.gbr", "board-B_Cu.gbr", "board.d356")
    )
    for source, target in zip(
        (_FIXTURES / "board-F_Cu.gbr", _FIXTURES / "board-B_Cu.gbr", _FIXTURES / "board.d356"),
        (fcu, bcu, d356),
        strict=True,
    ):
        target.write_bytes(source.read_bytes())
    return fcu, bcu, d356


def test_native_export_control_matches_every_terminal_and_net() -> None:
    report = _review(
        _FIXTURES / "board-F_Cu.gbr",
        _FIXTURES / "board-B_Cu.gbr",
        _FIXTURES / "board.d356",
    )

    assert report.status == "MATCHED"
    assert report.layer_names == ("F.Cu", "B.Cu")
    assert report.terminal_count == 6
    assert report.primitive_count == 10
    assert report.findings == ()


def test_plated_through_via_bridges_matching_components_on_both_layers() -> None:
    via = _FIXTURES / "via"
    report = _review(via / "board-F_Cu.gbr", via / "board-B_Cu.gbr", via / "board.d356")

    assert report.status == "MATCHED"
    assert report.layer_names == ("F.Cu", "B.Cu")
    assert report.terminal_count == 3
    assert report.primitive_count == 6
    assert report.findings == ()


def test_partial_plated_via_layer_evidence_stays_review_without_false_open(tmp_path: Path) -> None:
    via = _FIXTURES / "via"
    fcu, bcu, d356 = _copy_fixture(tmp_path)
    fcu.write_bytes((via / "board-F_Cu.gbr").read_bytes())
    bcu.write_bytes((via / "board-B_Cu.gbr").read_bytes())
    d356.write_bytes((via / "board.d356").read_bytes())
    original = bcu.read_text(encoding="ascii")
    mutated = original.replace("X10000000Y-5000000D03*\n%TD*%\n", "%TD*%\n", 1)
    assert mutated != original
    bcu.write_text(mutated, encoding="ascii")

    report = _review(fcu, bcu, d356)

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "blind or buried via spans" in report.findings[0].message


def test_polygon_region_command_is_not_misreported_as_a_supported_match(tmp_path: Path) -> None:
    fcu, bcu, d356 = _copy_fixture(tmp_path)
    original = fcu.read_text(encoding="ascii")
    mutated = original.replace("M02*\n", "G36*\nG37*\nM02*\n", 1)
    assert mutated != original
    fcu.write_text(mutated, encoding="ascii")

    report = _review(fcu, bcu, d356)

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "unsupported Gerber command 'G36*'" in report.findings[0].message


def test_review_opt_in_retains_ipcd356_for_release_export_verification() -> None:
    settings = ReleaseExportSettings(gerber_layers=("F.Cu", "B.Cu"), fabrication_copper_review=True)

    commands = command_arguments(settings, Path("projects/board/board"), Path("build/export"))

    assert "ipcd356" in commands
    assert commands["ipcd356"][-2:] == (
        "build/export/fabrication/board.d356",
        "projects/board/board.kicad_pcb",
    )
    assert "fabrication/board.d356" in required_artifacts(settings)


def test_cli_summary_exposes_review_findings_without_blocking_export() -> None:
    copper_review = _review(
        _FIXTURES / "board-F_Cu.gbr",
        _FIXTURES / "board-B_Cu.gbr",
        _FIXTURES / "board.d356",
        variant="uncomparable-variant",
    )
    report = ReleaseExportReport(
        project_id="synthetic-board",
        source=SourceState(commit="a" * 40, clean=True),
        toolchain_id="kicad-10.0.5",
        settings=ReleaseExportSettings(gerber_layers=("F.Cu", "B.Cu")),
        commands={},
        artifacts_sha256={},
        status="PASS",
        fabrication_copper_review=copper_review,
    )

    summary = format_text("export", report, Path("build/exports/synthetic"))

    assert "PASS: release export for synthetic-board" in summary
    assert "Fabrication copper-connectivity review: REVIEW (1 finding(s))" in summary
    assert "unsupported geometry remains REVIEW" in summary


def test_missing_pad_flash_is_reported_even_when_a_trace_reaches_the_terminal(
    tmp_path: Path,
) -> None:
    fcu, bcu, d356 = _copy_fixture(tmp_path)
    original = fcu.read_text(encoding="ascii")
    mutated = original.replace("X5000000Y-5000000D03*\n%TD*%\n", "%TD*%\n", 1)
    assert mutated != original
    fcu.write_text(mutated, encoding="ascii")

    report = _review(fcu, bcu, d356)

    assert report.status == "REVIEW"
    assert "MISSING_TERMINAL_COPPER" in {finding.code for finding in report.findings}
    assert any(finding.location == "(5.001260, -5.001260) mm" for finding in report.findings)


def test_missing_same_net_track_is_localized_as_disconnected_components(tmp_path: Path) -> None:
    fcu, bcu, d356 = _copy_fixture(tmp_path)
    original = fcu.read_text(encoding="ascii")
    mutated = original.replace("X5000000Y-10000000D02*\nX9000000Y-7500000D01*\n", "", 1)
    assert mutated != original
    fcu.write_text(mutated, encoding="ascii")

    report = _review(fcu, bcu, d356)

    assert report.status == "REVIEW"
    open_findings = [
        finding for finding in report.findings if finding.code == "OPEN_NET_COMPONENTS"
    ]
    assert [finding.nets for finding in open_findings] == [("RETURN_A",)]


def test_output_only_bridge_between_distinct_nets_is_reported(tmp_path: Path) -> None:
    fcu, bcu, d356 = _copy_fixture(tmp_path)
    original = fcu.read_text(encoding="ascii")
    mutation = (
        "%TD*%\n%TO.N,RETURN_A*%\nX15000000Y-5000000D02*\nX11000000Y-7500000D01*\n%TD*%\nM02*\n"
    )
    mutated = original.replace("%TD*%\nM02*\n", mutation, 1)
    assert mutated != original
    fcu.write_text(mutated, encoding="ascii")

    report = _review(fcu, bcu, d356)

    cross_net = [
        finding for finding in report.findings if finding.code == "CROSS_NET_COPPER_CONTACT"
    ]
    assert report.status == "REVIEW"
    assert any(finding.nets == ("RETURN_A", "RETURN_B") for finding in cross_net)


@pytest.mark.parametrize(
    ("version", "origin", "variant", "expected_layers"),
    (
        ("10.0.6", "absolute", None, 2),
        ("10.0.5", "plot", None, 2),
        ("10.0.5", "absolute", "alt", 2),
        ("10.0.5", "absolute", None, 3),
    ),
)
def test_unvalidated_scope_is_reviewed(
    version: str,
    origin: Literal["absolute", "plot"],
    variant: str | None,
    expected_layers: int,
) -> None:
    report = _review(
        _FIXTURES / "board-F_Cu.gbr",
        _FIXTURES / "board-B_Cu.gbr",
        _FIXTURES / "board.d356",
        version=version,
        origin=origin,
        variant=variant,
        expected_layers=expected_layers,
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
