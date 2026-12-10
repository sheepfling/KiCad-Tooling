"""Stable byte capture for source-bound fabrication review inputs."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.fabrication_evidence_capture import (
    capture_fabrication_inputs,
    select_fabrication_review_paths,
    verify_fabrication_review_inputs_unchanged,
)

pytestmark = [pytest.mark.evidence_lint, pytest.mark.pcb_lint]


def test_capture_hashes_and_retains_the_exact_input_bytes(tmp_path: Path) -> None:
    d356 = tmp_path / "board.d356"
    gerber = tmp_path / "board-F_Cu.gbr"
    drill = tmp_path / "board-PTH.drl"
    d356.write_bytes(b"d356 snapshot")
    gerber.write_bytes(b"gerber snapshot")
    drill.write_bytes(b"drill snapshot")

    captured = capture_fabrication_inputs(d356, (gerber,), (drill,))

    assert captured.d356 is not None
    assert captured.d356.content == b"d356 snapshot"
    assert captured.d356.sha256 == hashlib.sha256(b"d356 snapshot").hexdigest()
    assert captured.gerbers[0].content == b"gerber snapshot"
    assert captured.drills[0].content == b"drill snapshot"
    captured.assert_unchanged()


def test_capture_rejects_artifact_mutation_after_review_input_capture(tmp_path: Path) -> None:
    d356 = tmp_path / "board.d356"
    d356.write_bytes(b"original")
    captured = capture_fabrication_inputs(d356)
    d356.write_bytes(b"changed")

    with pytest.raises(ValueError, match="changed after capture"):
        captured.assert_unchanged()


def test_capture_rejects_duplicate_paths(tmp_path: Path) -> None:
    artifact = tmp_path / "board.d356"
    artifact.write_bytes(b"evidence")

    with pytest.raises(ValueError, match="paths must be unique"):
        capture_fabrication_inputs(artifact, (artifact,))


def test_review_input_inventory_rejects_an_added_gerber(tmp_path: Path) -> None:
    fabrication = tmp_path / "fabrication"
    fabrication.mkdir()
    (fabrication / "board.d356").write_bytes(b"netlist")
    (fabrication / "board-F_Cu.gbr").write_bytes(b"copper")
    paths = select_fabrication_review_paths(tmp_path, copper_enabled=True, drill_enabled=False)
    captured = paths.capture()
    (fabrication / "board-B_Cu.gbr").write_bytes(b"new layer")

    with pytest.raises(ValueError, match="input inventory changed"):
        verify_fabrication_review_inputs_unchanged(
            tmp_path,
            paths,
            captured,
            copper_enabled=True,
            drill_enabled=False,
        )
