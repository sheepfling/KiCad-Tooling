"""Deterministic review candidates for exported plated drill coordinates."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.exports import command_arguments, required_artifacts
from kicad_tooling.hwrepo.policy_issue_models import PolicyIssue
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from kicad_tooling.hwrepo.release_fabrication_drill_review import (
    review_plated_drill_locations,
)
from kicad_tooling.hwrepo.release_model_types import ReleaseClass
from kicad_tooling.hwrepo.release_report_models import (
    ReleaseExportReport,
    ReleaseReadinessReport,
)
from kicad_tooling.hwrepo.source_state_models import SourceState
from kicad_tooling.release import format_text

pytestmark = [pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-drill-review"
_D356 = _FIXTURES / "board.d356"
_PTH = _FIXTURES / "board-PTH.drl"
_NPTH = _FIXTURES / "board-NPTH.drl"


def test_supported_control_matches_only_plated_drill_hits() -> None:
    report = review_plated_drill_locations(
        _D356,
        (_PTH, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "MATCHED"
    assert report.netlist_plated_location_count == 1
    assert report.plated_drill_hit_count == 1
    assert report.matched_location_count == 1
    assert report.findings == ()


def test_missing_plated_drill_hit_is_a_localized_review_candidate(tmp_path: Path) -> None:
    drill = tmp_path / "fault-PTH.drl"
    drill.write_text(_PTH.read_text(encoding="ascii").replace("X10.0Y-5.0\n", ""))

    report = review_plated_drill_locations(
        _D356,
        (drill,),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["MISSING_PLATED_DRILL"]
    assert report.findings[0].location == "(9.999980, -5.001260) mm"


def test_unlisted_plated_drill_hit_is_a_localized_review_candidate(tmp_path: Path) -> None:
    drill = tmp_path / "extra-PTH.drl"
    drill.write_text(_PTH.read_text(encoding="ascii").replace("M30\n", "X20.0Y20.0\nM30\n"))

    report = review_plated_drill_locations(
        _D356,
        (drill,),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNEXPECTED_PLATED_DRILL"]
    assert report.findings[0].location == "(20.000000, 20.000000) mm"


def test_coordinate_tolerance_matching_is_one_to_one(tmp_path: Path) -> None:
    netlist = tmp_path / "nearby.d356"
    original = _D356.read_text(encoding="ascii")
    additional = "317RETURN           VIA        MD0218PA00X+003938Y-001969X0315Y0000R000S3\n"
    netlist.write_text(original.replace("999\n", additional + "999\n"))

    report = review_plated_drill_locations(
        netlist,
        (_PTH,),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert report.netlist_plated_location_count == 2
    assert report.plated_drill_hit_count == 1
    assert report.matched_location_count == 1
    assert [finding.code for finding in report.findings] == ["MISSING_PLATED_DRILL"]


@pytest.mark.parametrize(
    ("version", "origin"),
    (("10.0.6", "absolute"), ("10.0.5", "plot")),
)
def test_unvalidated_version_or_origin_stays_review_only(
    version: str, origin: Literal["absolute", "plot"]
) -> None:
    report = review_plated_drill_locations(
        _D356,
        (_PTH,),
        kicad_version=version,
        coordinate_origin=origin,
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]


def test_variant_specific_outputs_remain_review_only() -> None:
    report = review_plated_drill_locations(
        _D356,
        (_PTH,),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
        assembly_variant="Pilot-A",
    )

    assert report.status == "REVIEW"
    assert "assembly-variant" in report.findings[0].message


def test_review_report_is_repeatable_and_json_round_trips() -> None:
    first = review_plated_drill_locations(
        _D356,
        (_PTH, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    second = review_plated_drill_locations(
        _D356,
        (_PTH, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert first == second
    assert (
        ReleaseExportReport.model_validate_json(
            ReleaseExportReport(
                project_id="synthetic-board",
                source=SourceState(commit="a" * 40, clean=True),
                toolchain_id="kicad-10.0.5",
                settings=ReleaseExportSettings(
                    gerber_layers=("F.Cu",), fabrication_drill_review=True
                ),
                commands={},
                artifacts_sha256={},
                status="PASS",
                fabrication_drill_review=first,
            ).model_dump_json()
        ).fabrication_drill_review
        == first
    )


def test_review_opt_in_adds_ipcd356_export_and_retention() -> None:
    settings = ReleaseExportSettings(gerber_layers=("F.Cu",), fabrication_drill_review=True)

    commands = command_arguments(settings, Path("projects/board/board"), Path("build/export"))

    assert commands["ipcd356"][-2:] == (
        "build/export/fabrication/board.d356",
        "projects/board/board.kicad_pcb",
    )
    assert "fabrication/board.d356" in required_artifacts(settings)


def test_readiness_text_surfaces_drill_review_without_making_it_blocking() -> None:
    report = ReleaseReadinessReport(
        release_id="synthetic-release",
        release_class=ReleaseClass.ENGINEERING_REVIEW,
        status="PASS",
        issues=(),
        review_candidates=(
            PolicyIssue(
                code="FABRICATION_DRILL_REVIEW",
                location="synthetic-board",
                message="Review plated drill locations only: MISSING_PLATED_DRILL (10,-5) mm",
            ),
        ),
    )

    rendered = format_text("check", report)

    assert "Non-blocking review candidates: 1" in rendered
    assert "Review: FABRICATION_DRILL_REVIEW at synthetic-board" in rendered
