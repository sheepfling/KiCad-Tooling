"""Shared pinned-KiCad invocation for fabrication artifact regressions."""

from __future__ import annotations

from pathlib import Path

from tests.native_kicad_support import execute_kicad_cli


def run_kicad_cli(
    image: str,
    work: Path,
    fixture_directory: Path,
    output_directory: Path,
    board: Path,
    arguments: tuple[str, ...],
) -> None:
    """Run one command in the pinned KiCad lane and require clean completion."""
    command = execute_kicad_cli(
        image,
        ("kicad-cli", *arguments, str(board)),
        work,
        home_directory="fabrication-connectivity-native",
        fixture_directory=fixture_directory,
        output_directory=output_directory,
    )
    assert command.returncode == 0, command.stderr
    assert command.error is None


def export_fabrication_outputs(
    image: str,
    work: Path,
    fixture_directory: Path,
    output_directory: Path,
    board: Path,
    copper_layers: tuple[str, ...],
) -> None:
    """Export the analyzer's Gerber, drill, and IPC-D-356 input set."""
    run_kicad_cli(
        image,
        work,
        fixture_directory,
        output_directory,
        board,
        (
            "pcb",
            "export",
            "gerbers",
            "--layers",
            ",".join(copper_layers),
            "--no-protel-ext",
            "--check-zones",
            "--output",
            str(output_directory),
        ),
    )
    run_kicad_cli(
        image,
        work,
        fixture_directory,
        output_directory,
        board,
        (
            "pcb",
            "export",
            "drill",
            "--format",
            "excellon",
            "--excellon-separate-th",
            "--drill-origin",
            "absolute",
            "--excellon-units",
            "mm",
            "--output",
            str(output_directory),
        ),
    )
    run_kicad_cli(
        image,
        work,
        fixture_directory,
        output_directory,
        board,
        ("pcb", "export", "ipcd356", "--output", str(output_directory / "board.d356")),
    )


def export_solder_mask_gerbers(
    image: str,
    work: Path,
    fixture_directory: Path,
    output_directory: Path,
    board: Path,
) -> None:
    """Export the negative-polarity outer mask layers used by the source-mask check."""
    run_kicad_cli(
        image,
        work,
        fixture_directory,
        output_directory,
        board,
        (
            "pcb",
            "export",
            "gerbers",
            "--layers",
            "F.Mask,B.Mask",
            "--no-protel-ext",
            "--output",
            str(output_directory),
        ),
    )


def export_solder_paste_gerbers(
    image: str,
    work: Path,
    fixture_directory: Path,
    output_directory: Path,
    board: Path,
) -> None:
    """Export positive-polarity outer paste layers for the source-paste check."""
    run_kicad_cli(
        image,
        work,
        fixture_directory,
        output_directory,
        board,
        (
            "pcb",
            "export",
            "gerbers",
            "--layers",
            "F.Paste,B.Paste",
            "--no-protel-ext",
            "--output",
            str(output_directory),
        ),
    )


def remove_native_gerber_flash(text: str, x_mm: float, y_mm: float) -> str:
    """Remove exactly one KiCad-emitted D03 flash at the given board point."""
    command = f"X{round(x_mm * 1_000_000)}Y{round(-y_mm * 1_000_000)}D03*"
    if text.count(command) != 1:
        raise AssertionError(f"expected one native Gerber contact flash {command!r}")
    return text.replace(command, "", 1)
