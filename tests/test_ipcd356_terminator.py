"""Reject trailing or ambiguous IPC-D-356 records."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_ipcd356 import parse_ipcd356_bytes

pytestmark = [pytest.mark.release_lint, pytest.mark.pcb_lint]

FIXTURE = Path(__file__).parent / "fixtures/fabrication-drill-review/board.d356"


@pytest.mark.parametrize("trailer", [b"999\n", b"317unexpected\n", b"P  CODE 00\n"])
def test_data_after_terminator_is_rejected(trailer: bytes) -> None:
    with pytest.raises(ValueError, match="terminator"):
        parse_ipcd356_bytes(FIXTURE.read_bytes() + trailer)


def test_blank_lines_after_terminator_are_allowed() -> None:
    assert parse_ipcd356_bytes(FIXTURE.read_bytes() + b"\n") == parse_ipcd356_bytes(
        FIXTURE.read_bytes()
    )
