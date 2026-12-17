"""Ambiguous repeated drill output must not silently collapse to a match."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_fabrication_drill_review import review_plated_drill_locations

pytestmark = [pytest.mark.release_lint, pytest.mark.pcb_lint]

FIXTURES = Path(__file__).parent / "fixtures/fabrication-drill-review"


@pytest.mark.parametrize("separate_file", [False, True])
def test_duplicate_plated_hits_are_unsupported(tmp_path: Path, separate_file: bool) -> None:
    original = FIXTURES / "board-PTH.drl"
    text = original.read_text(encoding="ascii")
    repeated = tmp_path / "duplicate-PTH.drl"
    repeated.write_text(
        text if separate_file else text.replace("X10.0Y-5.0\n", "X10.0Y-5.0\nX10.0Y-5.0\n"),
        encoding="ascii",
    )
    files = (original, repeated) if separate_file else (repeated,)
    result = review_plated_drill_locations(
        FIXTURES / "board.d356",
        files,
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert result.status == "REVIEW"
    assert [finding.code for finding in result.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "repeats" in result.findings[0].message


def test_distinct_drill_files_remain_supported() -> None:
    result = review_plated_drill_locations(
        FIXTURES / "board.d356",
        (FIXTURES / "board-PTH.drl", FIXTURES / "board-NPTH.drl"),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert result.status == "MATCHED"


def test_plated_and_unplated_hits_cannot_share_a_location(tmp_path: Path) -> None:
    npth = tmp_path / "overlap-NPTH.drl"
    text = (FIXTURES / "board-NPTH.drl").read_text(encoding="ascii")
    npth.write_text(text.replace("X30.0Y-20.0", "X10.0Y-5.0"), encoding="ascii")
    result = review_plated_drill_locations(
        FIXTURES / "board.d356",
        (FIXTURES / "board-PTH.drl", npth),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert result.status == "REVIEW"
    assert [finding.code for finding in result.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "Plated and unplated" in result.findings[0].message


@pytest.mark.parametrize("command", ["M00", "G92", "FMAT,3", "M71"])
def test_unknown_excellon_commands_cannot_silently_match(tmp_path: Path, command: str) -> None:
    original = (FIXTURES / "board-PTH.drl").read_text(encoding="ascii")
    drill = tmp_path / "unknown-command.drl"
    drill.write_text(original.replace("T1\n", f"T1\n{command}\n"), encoding="ascii")
    result = review_plated_drill_locations(
        FIXTURES / "board.d356",
        (drill, FIXTURES / "board-NPTH.drl"),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert result.status == "REVIEW"
    assert [finding.code for finding in result.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "unsupported command" in result.findings[0].message


@pytest.mark.parametrize(
    "mutation",
    [
        lambda text: text.replace("M30\n", "M30\nX12.0Y-5.0\n"),
        lambda text: text.replace("%\n", "%\n%\n"),
        lambda text: text.replace("G90\n", "G90\nG90\n"),
        lambda text: text.replace("METRIC\n", "").replace("G05\n", "METRIC\nG05\n"),
    ],
)
def test_invalid_excellon_command_order_is_unsupported(tmp_path: Path, mutation) -> None:
    original = (FIXTURES / "board-PTH.drl").read_text(encoding="ascii")
    drill = tmp_path / "invalid-sequence.drl"
    drill.write_text(mutation(original), encoding="ascii")
    result = review_plated_drill_locations(
        FIXTURES / "board.d356",
        (drill, FIXTURES / "board-NPTH.drl"),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert result.status == "REVIEW"
    assert [finding.code for finding in result.findings] == ["UNSUPPORTED_EVIDENCE"]


def test_duplicate_ipc_drill_record_is_unsupported(tmp_path: Path) -> None:
    original = (FIXTURES / "board.d356").read_text(encoding="ascii")
    record = next(line for line in original.splitlines() if line.startswith("317"))
    duplicate = tmp_path / "duplicate.d356"
    duplicate.write_text(original.replace("999\n", f"{record}\n999\n"), encoding="ascii")
    result = review_plated_drill_locations(
        duplicate,
        (FIXTURES / "board-PTH.drl", FIXTURES / "board-NPTH.drl"),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert result.status == "REVIEW"
    assert [finding.code for finding in result.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "repeat one location" in result.findings[0].message


def test_blind_vias_cannot_match_through_drill_files(tmp_path: Path) -> None:
    fixture = Path(__file__).parent / "fixtures/fabrication-copper-review/blind-buried-vias.d356"
    result = review_plated_drill_locations(
        fixture,
        (FIXTURES / "board-PTH.drl",),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert result.status == "REVIEW"
    assert [finding.code for finding in result.findings] == ["UNSUPPORTED_EVIDENCE"]
    assert "layer-specific" in result.findings[0].message


@pytest.mark.parametrize("function", ["Plated,0,2,PTH", "Plated,2,1,PTH", "Plated,1,2,extra,PTH"])
def test_invalid_through_drill_file_function_is_unsupported(tmp_path: Path, function: str) -> None:
    original = (FIXTURES / "board-PTH.drl").read_text(encoding="ascii")
    drill = tmp_path / "invalid-function.drl"
    drill.write_text(original.replace("Plated,1,2,PTH", function), encoding="ascii")
    result = review_plated_drill_locations(
        FIXTURES / "board.d356",
        (drill, FIXTURES / "board-NPTH.drl"),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert result.status == "REVIEW"
    assert [finding.code for finding in result.findings] == ["UNSUPPORTED_EVIDENCE"]


@pytest.mark.parametrize("mutation", ["late_function", "late_format", "duplicate_format"])
def test_drill_metadata_must_be_unique_and_in_header(tmp_path: Path, mutation: str) -> None:
    original = (FIXTURES / "board-PTH.drl").read_text(encoding="ascii")
    lines = original.splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if "TF.FileFunction" in line)
    format_index = next(i for i, line in enumerate(lines) if "FORMAT=" in line)
    if mutation == "late_function":
        header = lines.pop(index)
        lines.insert(lines.index("M30\n"), header)
    elif mutation == "late_format":
        header = lines.pop(format_index)
        lines.insert(lines.index("M30\n"), header)
    else:
        lines.insert(format_index, lines[format_index])
    drill = tmp_path / "metadata.drl"
    drill.write_text("".join(lines), encoding="ascii")
    result = review_plated_drill_locations(
        FIXTURES / "board.d356",
        (drill, FIXTURES / "board-NPTH.drl"),
        kicad_version="10.0.5",
        coordinate_origin="absolute",
    )
    assert result.status == "REVIEW"
    assert [finding.code for finding in result.findings] == ["UNSUPPORTED_EVIDENCE"]
