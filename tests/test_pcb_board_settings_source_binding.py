"""Ensure the parsed board bytes match the recorded source hash."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo import pcb_drc_board_settings
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_reader_rejects_different_bytes_even_if_path_hash_matches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, "(kicad_pcb (general (thickness 1.6)))"
    )
    original_reader = pcb_drc_board_settings.read_regular_bytes

    def changed_read(path: Path):
        content, stat = original_reader(path)
        return content.replace(b"1.6", b"0.8"), stat

    monkeypatch.setattr(pcb_drc_board_settings, "read_regular_bytes", changed_read)
    with pytest.raises(ValueError, match="changed during design-lint inspection"):
        pcb_drc_board_settings.source_bound_pcb_board_settings(root, config, hashes)
    assert board.read_text().endswith("1.6)))")


def test_board_reader_retains_matching_bytes(tmp_path: Path) -> None:
    source = "(kicad_pcb (general (thickness 1.6)))"
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, source)
    observed = pcb_drc_board_settings.source_bound_pcb_board_settings(root, config, hashes)
    assert observed is not None
    assert observed.document == source
    assert hashes[observed.board_path] == observed.source_sha256
