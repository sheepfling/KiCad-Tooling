"""Deterministic parsing and policy checks for IPC-D-356A via spans."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.release_fabrication_copper_geometry import validate_plated_terminals
from kicad_tooling.hwrepo.release_fabrication_drill_review import _parse_d356_drill_locations
from kicad_tooling.hwrepo.release_ipcd356 import (
    parse_ipcd356_bytes,
    validate_ipcd356_via_layer_spans,
)

pytestmark = [pytest.mark.release_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]

_D356 = Path(__file__).parent / "fixtures/fabrication-copper-review/blind-buried-vias.d356"


def test_d356a_parser_preserves_blind_and_buried_via_spans() -> None:
    records = parse_ipcd356_bytes(_D356.read_bytes())

    assert [(record.code, record.layer_span) for record in records if record.code == "307"] == [
        ("307", (1, 2)),
        ("307", (2, 3)),
        ("307", (3, 4)),
    ]
    assert sum(record.code == "027" for record in records) == 2
    terminals = validate_plated_terminals(records)
    assert len(terminals) == 5
    assert all(record.code != "027" for record in terminals)
    validate_ipcd356_via_layer_spans(records, 4)


def test_d356a_blind_and_buried_drills_are_plated_not_np_th() -> None:
    plated, unplated = _parse_d356_drill_locations(_D356)

    assert len(plated) == 3
    assert set(plated.values()) == {299_720}
    assert unplated == {}


def test_d356a_vias_require_version_and_explicit_layer_span() -> None:
    original = _D356.read_bytes()

    with pytest.raises(ValueError, match="requires D356A"):
        parse_ipcd356_bytes(original.replace(b"P  VER   IPC-D-356A", b"P  VER   IPC-D-356 "))
    with pytest.raises(ValueError, match="layer span"):
        parse_ipcd356_bytes(original.replace(b"L01L02", b"      ", 1))


def test_d356a_027_continuation_must_match_its_preceding_via() -> None:
    malformed = _D356.read_bytes().replace(b"027RETURN", b"027OTHER_", 1)

    with pytest.raises(ValueError, match="not attached to its matching 307 via"):
        parse_ipcd356_bytes(malformed)


def test_d356a_spans_must_fit_stack_and_match_blind_via_continuations() -> None:
    records = parse_ipcd356_bytes(_D356.read_bytes())
    with pytest.raises(ValueError, match="exceeds the selected copper stack"):
        validate_ipcd356_via_layer_spans(records, 3)
    full_stack = parse_ipcd356_bytes(_D356.read_bytes().replace(b"L01L02", b"L01L04", 1))
    with pytest.raises(ValueError, match="covers the full stack; expected 317"):
        validate_ipcd356_via_layer_spans(full_stack, 4)

    without_first_continuation = tuple(record for record in records if record.code != "027")
    with pytest.raises(ValueError, match="continuation does not match its layer span"):
        validate_ipcd356_via_layer_spans(without_first_continuation, 4)


def test_older_blind_via_record_without_d356a_layer_data_stays_unsupported() -> None:
    legacy = b"P  CODE 00\nP  UNITS CUST 0\n307RETURN           VIA        MD0118PA01X+003937Y-001969\n999\n"

    with pytest.raises(ValueError, match="requires D356A"):
        parse_ipcd356_bytes(legacy)
