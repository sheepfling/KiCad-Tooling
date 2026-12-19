"""Retained PCB settings must match their claimed source digest."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.evidence import digest_bytes
from kicad_tooling.hwrepo.pcb_drc_board_settings import SourceBoundPcbBoardSettings
from kicad_tooling.hwrepo.pcb_drc_project_settings import SourceBoundPcbDrcProjectSettings

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_board_document_cannot_be_replaced_without_its_digest() -> None:
    document = "(kicad_pcb)\r\n"
    source = SourceBoundPcbBoardSettings(
        board_path="board.kicad_pcb",
        source_sha256=digest_bytes(document.encode()),
        kicad_version="10.0.5",
        document=document,
    )
    assert replace(source, document=document) == source
    with pytest.raises(ValueError, match="differs from its source digest"):
        replace(source, document="(kicad_pcb (general))")


def test_project_document_cannot_be_replaced_without_its_digest() -> None:
    document = '{"board": {}}\n'
    source = SourceBoundPcbDrcProjectSettings(
        project_path="board.kicad_pro",
        source_sha256=digest_bytes(document.encode()),
        kicad_version="10.0.5",
        document=document,
    )
    assert replace(source, document=document) == source
    with pytest.raises(ValueError, match="differs from its source digest"):
        replace(source, document='{"board": {"design_settings": {}}}')
