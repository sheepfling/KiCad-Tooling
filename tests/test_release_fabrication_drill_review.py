"""Deterministic review candidates for exported plated drill coordinates."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.exports import command_arguments, required_artifacts
from kicad_tooling.hwrepo.policy_issue_models import PolicyIssue
from kicad_tooling.hwrepo.project_models import ReleaseExportSettings
from kicad_tooling.hwrepo.release_fabrication_drill_review import (
    review_plated_drill_locations,
)
from kicad_tooling.hwrepo.release_fabrication_models import FabricationDrillReview
from kicad_tooling.hwrepo.release_model_types import ReleaseClass
from kicad_tooling.hwrepo.release_report_models import (
    ReleaseExportReport,
    ReleaseReadinessReport,
)
from kicad_tooling.hwrepo.source_state_models import SourceState
from kicad_tooling.release import format_text

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_FIXTURES = Path(__file__).parent / "fixtures/fabrication-drill-review"
_D356 = _FIXTURES / "board.d356"
_PTH = _FIXTURES / "board-PTH.drl"
_NPTH = _FIXTURES / "board-NPTH.drl"


def test_supported_control_matches_plated_and_unplated_drill_hits() -> None:
    report = review_plated_drill_locations(
        _D356,
        (_PTH, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "MATCHED"
    assert report.netlist_plated_location_count == 1
    assert report.plated_drill_hit_count == 1
    assert report.netlist_unplated_location_count == 1
    assert report.unplated_drill_hit_count == 1
    assert report.matched_location_count == 2
    assert report.scope == "plated_and_unplated_drill_locations"
    assert report.findings == ()


def test_missing_plated_drill_hit_is_a_localized_review_candidate(tmp_path: Path) -> None:
    drill = tmp_path / "fault-PTH.drl"
    drill.write_text(_PTH.read_text(encoding="ascii").replace("X10.0Y-5.0\n", ""))

    report = review_plated_drill_locations(
        _D356,
        (drill, _NPTH),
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
        (drill, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNEXPECTED_PLATED_DRILL"]
    assert report.findings[0].location == "(20.000000, 20.000000) mm"


def test_missing_nonplated_drill_hit_is_a_localized_review_candidate(tmp_path: Path) -> None:
    drill = tmp_path / "fault-NPTH.drl"
    drill.write_text(_NPTH.read_text(encoding="ascii").replace("X30.0Y-20.0\n", ""))

    report = review_plated_drill_locations(
        _D356,
        (_PTH, drill),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["MISSING_UNPLATED_DRILL"]
    assert report.findings[0].location == "(29.999940, -19.999960) mm"


def test_unlisted_nonplated_drill_hit_is_a_localized_review_candidate(tmp_path: Path) -> None:
    netlist = tmp_path / "no-npth.d356"
    netlist.write_text(
        _D356.read_text(encoding="ascii").replace(
            "367N/C              H3          D0394UA00X+011811Y-007874X0787Y0000R000S0\n",
            "",
        )
    )

    report = review_plated_drill_locations(
        netlist,
        (_PTH, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNEXPECTED_UNPLATED_DRILL"]
    assert report.findings[0].location == "(30.000000, -20.000000) mm"


@pytest.mark.parametrize(
    ("source", "old_tool", "new_tool", "expected_nm", "actual_nm"),
    (
        (_PTH, "T1C0.300", "T1C0.302", 299_720, 302_000),
        (_NPTH, "T1C1.000", "T1C1.003", 1_000_760, 1_003_000),
    ),
)
def test_drill_tool_size_mismatch_is_a_typed_review_candidate(
    tmp_path: Path,
    source: Path,
    old_tool: str,
    new_tool: str,
    expected_nm: int,
    actual_nm: int,
) -> None:
    pth = tmp_path / "board-PTH.drl"
    npth = tmp_path / "board-NPTH.drl"
    pth.write_text(_PTH.read_text(encoding="ascii"), encoding="ascii")
    npth_text = _NPTH.read_text(encoding="ascii")
    npth.write_text(npth_text, encoding="ascii")
    if source == _PTH:
        original = _PTH.read_text(encoding="ascii")
        changed = original.replace(old_tool, new_tool)
        assert changed != original
        pth.write_text(changed, encoding="ascii")
    else:
        changed = npth_text.replace(old_tool, new_tool)
        assert changed != npth_text
        npth.write_text(changed, encoding="ascii")

    report = review_plated_drill_locations(
        _D356,
        (pth, npth),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["DRILL_SIZE_MISMATCH"], report.findings
    finding = report.findings[0]
    assert finding.d356_drill_diameter_nm == expected_nm
    assert finding.excellon_tool_diameter_nm == actual_nm
    assert finding.diameter_tolerance_nm == 1_770
    assert type(report).model_validate_json(report.model_dump_json()) == report


@pytest.mark.parametrize("tool", ("T1C0.301", "T1C0.30"))
def test_drill_size_quantization_stays_within_review_tolerance(tmp_path: Path, tool: str) -> None:
    drill = tmp_path / "rounded-PTH.drl"
    drill.write_text(_PTH.read_text(encoding="ascii").replace("T1C0.300", tool), encoding="ascii")

    report = review_plated_drill_locations(
        _D356,
        (drill, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "MATCHED"
    assert report.findings == ()


def test_conflicting_drill_sizes_at_one_d356_location_stay_review_only(
    tmp_path: Path,
) -> None:
    netlist = tmp_path / "conflicting-hole-sizes.d356"
    original = _D356.read_text(encoding="ascii")
    extra = "317RETURN           VIA        MD0218PA00X+003937Y-001969X0315Y0000R000S3\n"
    netlist.write_text(original.replace("999\n", extra + "999\n"), encoding="ascii")

    report = review_plated_drill_locations(
        netlist,
        (_PTH, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "conflicting sizes" in report.findings[0].message


def test_board_without_nonplated_holes_does_not_need_an_npth_file(tmp_path: Path) -> None:
    netlist = tmp_path / "no-npth.d356"
    netlist.write_text(
        _D356.read_text(encoding="ascii").replace(
            "367N/C              H3          D0394UA00X+011811Y-007874X0787Y0000R000S0\n",
            "",
        )
    )

    report = review_plated_drill_locations(
        netlist,
        (_PTH,),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "MATCHED"
    assert report.netlist_unplated_location_count == 0
    assert report.unplated_drill_hit_count == 0
    assert report.matched_location_count == 1


def test_expected_nonplated_hole_without_npth_output_is_unsupported_evidence() -> None:
    report = review_plated_drill_locations(
        _D356,
        (_PTH,),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert report.findings[0].location == "non-plated drill output"


def test_unsupported_drill_file_function_keeps_comparison_in_review(tmp_path: Path) -> None:
    unknown = tmp_path / "unknown.drl"
    unknown.write_text(_PTH.read_text(encoding="ascii").replace(",Plated,", ",Unknown,"))

    report = review_plated_drill_locations(
        _D356,
        (_PTH, _NPTH, unknown),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "no supported KiCad PTH or NPTH" in report.findings[0].message


def test_unplated_drill_field_must_match_ipc_record_kind(tmp_path: Path) -> None:
    netlist = tmp_path / "wrong-plating.d356"
    netlist.write_text(
        _D356.read_text(encoding="ascii").replace("D0394U", "D0394P", 1),
        encoding="ascii",
    )

    report = review_plated_drill_locations(
        netlist,
        (_PTH, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert [finding.code for finding in report.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "inconsistent plating code" in report.findings[0].message


def test_through_hole_record_without_drill_field_does_not_claim_a_drill(tmp_path: Path) -> None:
    netlist = tmp_path / "no-through-drill-field.d356"
    netlist.write_text(
        _D356.read_text(encoding="ascii").replace("D0118P", "      ", 1),
        encoding="ascii",
    )

    report = review_plated_drill_locations(
        netlist,
        (_PTH, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert report.netlist_plated_location_count == 0
    assert [finding.code for finding in report.findings] == ["UNEXPECTED_PLATED_DRILL"]


def test_coordinate_tolerance_matching_is_one_to_one(tmp_path: Path) -> None:
    netlist = tmp_path / "nearby.d356"
    original = _D356.read_text(encoding="ascii")
    additional = "317RETURN           VIA        MD0118PA00X+003938Y-001969X0315Y0000R000S3\n"
    netlist.write_text(original.replace("999\n", additional + "999\n"))

    report = review_plated_drill_locations(
        netlist,
        (_PTH, _NPTH),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )

    assert report.status == "REVIEW"
    assert report.netlist_plated_location_count == 2
    assert report.plated_drill_hit_count == 1
    assert report.matched_location_count == 2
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
    legacy_payload = first.model_dump(mode="json")
    legacy_payload["scope"] = "plated_drill_locations_only"
    legacy_payload["matched_location_count"] = 1
    legacy_payload.pop("netlist_unplated_location_count")
    legacy_payload.pop("unplated_drill_hit_count")
    assert FabricationDrillReview.model_validate_json(json.dumps(legacy_payload)).scope == (
        "plated_drill_locations_only"
    )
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
                message="Review plated and unplated drill locations: MISSING_PLATED_DRILL (10,-5) mm",
            ),
        ),
    )

    rendered = format_text("check", report)

    assert "Non-blocking review candidates: 1" in rendered
    assert "Review: FABRICATION_DRILL_REVIEW at synthetic-board" in rendered
