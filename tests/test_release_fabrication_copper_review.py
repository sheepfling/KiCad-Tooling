"""Deterministic source-bound review of a bounded Gerber copper subset."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.command_evidence_models import CommandEvidence
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.exports import command_arguments, required_artifacts
from kicad_tooling.hwrepo.fabrication_review_pipeline import verify_fabrication_review_receipt
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from kicad_tooling.hwrepo.release_fabrication_copper_models import FabricationCopperReview
from kicad_tooling.hwrepo.release_fabrication_copper_review import (
    review_fabrication_copper_connectivity,
)
from kicad_tooling.hwrepo.release_report_models import ReleaseExportReport
from kicad_tooling.hwrepo.source_state_models import SourceState
from kicad_tooling.release import format_text

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-copper-review"
_ZONE_HOLE = _FIXTURES / "zone-hole"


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


def _copy_fixture(tmp_path: Path, source_directory: Path = _FIXTURES) -> tuple[Path, Path, Path]:
    fcu, bcu, d356 = (
        tmp_path / name for name in ("board-F_Cu.gbr", "board-B_Cu.gbr", "board.d356")
    )
    for source, target in zip(
        (
            source_directory / "board-F_Cu.gbr",
            source_directory / "board-B_Cu.gbr",
            source_directory / "board.d356",
        ),
        (fcu, bcu, d356),
        strict=True,
    ):
        target.write_bytes(source.read_bytes())
    return fcu, bcu, d356


def _fill_region_with_fixture_bounds(original: str) -> str:
    region_start = original.index("G36*\n")
    region_end = original.index("G37*\n", region_start) + len("G37*\n")
    filled_region = (
        "G36*\nX0Y0D02*\nG01*\nX20000000Y0D01*\n"
        "X20000000Y-10000000D01*\nX0Y-10000000D01*\nX0Y0D01*\nG37*\n"
    )
    return original[:region_start] + filled_region + original[region_end:]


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


def test_mirrored_copper_output_does_not_match_unchanged_d356(tmp_path: Path) -> None:
    fcu, bcu, d356 = _copy_fixture(tmp_path)
    original = fcu.read_text(encoding="ascii")
    mirrored = re.sub(
        r"(?m)^X([+-]?\d+)Y([+-]?\d+)(D0?[123]\*?)$",
        lambda match: f"X{-int(match[1])}Y{match[2]}{match[3]}",
        original,
    )
    assert mirrored != original
    fcu.write_text(mirrored, encoding="ascii")

    report = _review(fcu, bcu, d356)

    assert report.status == "REVIEW"
    codes = {finding.code for finding in report.findings}
    assert "MISSING_TERMINAL_COPPER" in codes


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


def test_empty_polygon_region_is_not_misreported_as_a_supported_match(tmp_path: Path) -> None:
    fcu, bcu, d356 = _copy_fixture(tmp_path, _FIXTURES / "zone")
    original = fcu.read_text(encoding="ascii")
    mutated = original.replace(
        "G37*\n%TD.AperFunction*%", "G37*\nG36*\nG37*\n%TD.AperFunction*%", 1
    )
    assert mutated != original
    fcu.write_text(mutated, encoding="ascii")

    report = _review(fcu, bcu, d356)

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "region is empty or does not close explicitly" in report.findings[0].message


def test_solid_connected_native_zone_matches_both_d356_terminals() -> None:
    zone = _FIXTURES / "zone"
    report = _review(zone / "board-F_Cu.gbr", zone / "board-B_Cu.gbr", zone / "board.d356")

    assert report.status == "MATCHED"
    assert report.scope == "positive_x2_circular_primitives_and_linear_regions"
    assert report.terminal_count == 2
    assert report.primitive_count == 2
    assert report.region_count == 1
    assert report.findings == ()


def test_legacy_linear_region_scope_remains_readable_in_saved_reviews() -> None:
    zone = _FIXTURES / "zone"
    report = _review(zone / "board-F_Cu.gbr", zone / "board-B_Cu.gbr", zone / "board.d356")
    historical = report.model_dump()
    historical["scope"] = "positive_x2_circular_primitives_and_single_contour_linear_regions"

    restored = FabricationCopperReview.model_validate(historical)

    assert restored.scope == historical["scope"]
    assert restored.status == "MATCHED"


def test_native_cut_in_zone_hole_matches_foreign_net_terminal() -> None:
    report = _review(
        _ZONE_HOLE / "board-F_Cu.gbr",
        _ZONE_HOLE / "board-B_Cu.gbr",
        _ZONE_HOLE / "board.d356",
    )

    assert report.status == "MATCHED"
    assert report.terminal_count == 3
    assert report.primitive_count == 3
    assert report.region_count == 1
    assert report.findings == ()


def test_filling_native_cut_in_zone_hole_reports_cross_net_contact(tmp_path: Path) -> None:
    fcu, bcu, d356 = _copy_fixture(tmp_path, _ZONE_HOLE)
    original = fcu.read_text(encoding="ascii")
    mutated = _fill_region_with_fixture_bounds(original)
    assert mutated != original
    fcu.write_text(mutated, encoding="ascii")

    report = _review(fcu, bcu, d356)

    cross_net = [
        finding for finding in report.findings if finding.code == "CROSS_NET_COPPER_CONTACT"
    ]
    assert report.status == "REVIEW"
    assert any(finding.nets == ("RETURN", "SIGNAL") for finding in cross_net)


def test_native_zone_with_two_holes_matches_both_foreign_net_terminals() -> None:
    multiple = _FIXTURES / "zone-multiple-holes"
    report = _review(
        multiple / "board-F_Cu.gbr",
        multiple / "board-B_Cu.gbr",
        multiple / "board.d356",
    )

    assert report.status == "MATCHED"
    assert report.terminal_count == 4
    assert report.primitive_count == 4
    assert report.region_count == 1
    assert report.findings == ()


def test_filling_two_native_zone_holes_reports_each_cross_net_contact(tmp_path: Path) -> None:
    multiple = _FIXTURES / "zone-multiple-holes"
    fcu, bcu, d356 = _copy_fixture(tmp_path, multiple)
    original = fcu.read_text(encoding="ascii")
    mutated = _fill_region_with_fixture_bounds(original)
    assert mutated != original
    fcu.write_text(mutated, encoding="ascii")

    report = _review(fcu, bcu, d356)
    cross_nets = {
        finding.nets for finding in report.findings if finding.code == "CROSS_NET_COPPER_CONTACT"
    }

    assert report.status == "REVIEW"
    assert {("RETURN", "SIGNAL"), ("RETURN", "SIGNAL_B")} <= cross_nets


def test_removing_native_zone_reports_disconnected_same_net_pads(tmp_path: Path) -> None:
    zone = _FIXTURES / "zone"
    fcu, bcu, d356 = _copy_fixture(tmp_path, zone)
    original = fcu.read_text(encoding="ascii")
    start = original.index("G36*\n")
    end = original.index("G37*\n", start) + len("G37*\n")
    fcu.write_text(original[:start] + original[end:], encoding="ascii")

    report = _review(fcu, bcu, d356)

    assert report.status == "REVIEW"
    open_findings = [
        finding for finding in report.findings if finding.code == "OPEN_NET_COMPONENTS"
    ]
    assert [finding.nets for finding in open_findings] == [("RETURN",)]


def test_native_zone_bridge_to_wrong_net_reports_cross_net_contact(tmp_path: Path) -> None:
    zone = _FIXTURES / "zone"
    fcu, bcu, d356 = _copy_fixture(tmp_path, zone)
    original = fcu.read_text(encoding="ascii")
    mutated = original.replace(
        "%TA.AperFunction,Conductor*%\n%TO.N,RETURN*%",
        "%TA.AperFunction,Conductor*%\n%TO.N,RETURN_B*%",
        1,
    )
    assert mutated != original
    fcu.write_text(mutated, encoding="ascii")

    report = _review(fcu, bcu, d356)

    assert report.status == "REVIEW"
    assert any(
        finding.nets == ("RETURN", "RETURN_B")
        for finding in report.findings
        if finding.code == "CROSS_NET_COPPER_CONTACT"
    )


def test_self_intersecting_native_zone_returns_review(tmp_path: Path) -> None:
    zone = _FIXTURES / "zone"
    fcu, bcu, d356 = _copy_fixture(tmp_path, zone)
    original = fcu.read_text(encoding="ascii")
    start = original.index("G36*\n") + len("G36*\n")
    end = original.index("G37*\n", start)
    bow_tie = "X0Y0D02*\nG01*\nX4000000Y4000000D01*\nX0Y3000000D01*\nX3000000Y0D01*\nX0Y0D01*\n"
    fcu.write_text(original[:start] + bow_tie + original[end:], encoding="ascii")

    report = _review(fcu, bcu, d356)

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "region is self-intersecting" in report.findings[0].message


def test_review_opt_in_retains_ipcd356_for_release_export_verification() -> None:
    settings = ReleaseExportSettings(gerber_layers=("F.Cu", "B.Cu"), fabrication_copper_review=True)

    commands = command_arguments(settings, Path("projects/board/board"), Path("build/export"))

    assert "ipcd356" in commands
    assert commands["ipcd356"][-2:] == (
        "build/export/fabrication/board.d356",
        "projects/board/board.kicad_pcb",
    )
    assert "fabrication/board.d356" in required_artifacts(settings)


def test_receipt_verification_replays_hashed_copper_inputs(tmp_path: Path) -> None:
    output = tmp_path / "build/export"
    fabrication = output / "fabrication"
    fabrication.mkdir(parents=True)
    fixture_files = (
        ("board-F_Cu.gbr", _FIXTURES / "board-F_Cu.gbr"),
        ("board-B_Cu.gbr", _FIXTURES / "board-B_Cu.gbr"),
        ("board.d356", _FIXTURES / "board.d356"),
    )
    for name, source in fixture_files:
        (fabrication / name).write_bytes(source.read_bytes())
    settings = ReleaseExportSettings(gerber_layers=("F.Cu", "B.Cu"), fabrication_copper_review=True)
    hashes = {f"fabrication/{name}": digest(fabrication / name) for name, _source in fixture_files}
    report = ReleaseExportReport(
        project_id="synthetic-board",
        source=SourceState(commit="a" * 40, clean=True),
        toolchain_id="kicad-10.0.5",
        settings=settings,
        commands={
            "version": CommandEvidence(
                argv=("kicad-cli", "version"),
                started_utc="2026-12-10T00:00:00Z",
                returncode=0,
                stdout="10.0.5\n",
            )
        },
        artifacts_sha256=hashes,
        status="PASS",
        fabrication_copper_review=_review(
            fabrication / "board-F_Cu.gbr",
            fabrication / "board-B_Cu.gbr",
            fabrication / "board.d356",
        ),
    )

    verify_fabrication_review_receipt(output, report, settings)

    changed = fabrication / "board-F_Cu.gbr"
    changed.write_bytes(changed.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Missing or changed release export"):
        verify_fabrication_review_receipt(output, report, settings)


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
