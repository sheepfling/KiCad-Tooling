"""Retained ERC settings must match their claimed source digest."""

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.evidence import digest_bytes
from kicad_tooling.hwrepo.schematic_erc_settings import SourceBoundErcSettings

pytestmark = [pytest.mark.design_lint, pytest.mark.schematic_lint]


def test_erc_document_cannot_be_replaced_without_its_digest() -> None:
    document = '{"erc": {}}'
    source = SourceBoundErcSettings(
        path="board.kicad_pro",
        sha256=digest_bytes(document.encode()),
        kicad_version="10.0.5",
        document=document,
    )
    assert replace(source, document=document) == source
    with pytest.raises(ValueError, match="differs from its source digest"):
        replace(source, document='{"erc": {"rule_severities": {}}}')
