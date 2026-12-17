"""Preserve native DRC item identity without inventing missing UUIDs."""

import pytest

from kicad_tooling.hwrepo.findings_view_mapping import drc_finding
from kicad_tooling.hwrepo.native_drc_findings import parse_native_drc

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def _report(item: dict[str, object]) -> dict[str, object]:
    return {
        "kicad_version": "10.0.5",
        "source": "board.kicad_pcb",
        "coordinate_units": "mm",
        "violations": [
            {
                "type": "clearance",
                "severity": "error",
                "description": "Clearance violation",
                "items": [item],
            }
        ],
    }


def test_native_item_uuid_is_retained() -> None:
    uuid = "00000000-0000-0000-0000-000000000001"
    report = parse_native_drc(
        _report({"description": "Track", "uuid": uuid, "pos": {"x": 1, "y": 2}})
    )
    assert report.findings[0].items[0].uuid == uuid


def test_legacy_item_without_uuid_remains_unidentified() -> None:
    report = parse_native_drc(_report({"description": "Track"}))
    assert report.findings[0].items[0].uuid is None


@pytest.mark.parametrize("uuid", ("", " ", 123, False))
def test_invalid_item_identity_is_rejected(uuid: object) -> None:
    with pytest.raises(ValueError, match="UUID"):
        parse_native_drc(_report({"uuid": uuid}))


def test_review_view_preserves_item_identity_and_unknown_positions() -> None:
    report = _report({"description": "Track", "uuid": "track-id"})
    finding = parse_native_drc(report).findings[0]
    projected = drc_finding(finding, None, "10.0.5", "mm")
    assert projected.evidence["native_item_uuids"] == ("track-id",)

    report = _report({"description": "Track"})
    finding = parse_native_drc(report).findings[0]
    projected = drc_finding(finding, None, "10.0.5", "mm")
    assert projected.evidence["native_item_uuids"] == ("",)
