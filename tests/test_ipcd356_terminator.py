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


@pytest.mark.parametrize("header", [b"P  CODE 01\n", b"P  UNITS CUST 1\n"])
def test_conflicting_headers_cannot_change_coordinate_interpretation(header: bytes) -> None:
    data = FIXTURE.read_bytes().replace(b"P  arrayDim", header + b"P  arrayDim")
    with pytest.raises(ValueError, match="conflicting code or units"):
        parse_ipcd356_bytes(data)


def test_version_prefix_cannot_enable_d356a_records() -> None:
    fixture = Path(__file__).parent / "fixtures/fabrication-copper-review/blind-buried-vias.d356"
    malformed = fixture.read_bytes().replace(b"IPC-D-356A", b"IPC-D-356AB")
    with pytest.raises(ValueError, match="requires D356A"):
        parse_ipcd356_bytes(malformed)


def test_conflicting_version_headers_are_rejected() -> None:
    fixture = Path(__file__).parent / "fixtures/fabrication-copper-review/blind-buried-vias.d356"
    malformed = fixture.read_bytes().replace(
        b"P  VER   IPC-D-356A", b"P  VER   IPC-D-356\nP  VER   IPC-D-356A"
    )
    with pytest.raises(ValueError, match="conflicting versions"):
        parse_ipcd356_bytes(malformed)


def test_header_after_records_cannot_reinterpret_earlier_records() -> None:
    data = FIXTURE.read_bytes().replace(b"999\n", b"P  UNITS CUST 0\n999\n")
    with pytest.raises(ValueError, match="header appears after records"):
        parse_ipcd356_bytes(data)
