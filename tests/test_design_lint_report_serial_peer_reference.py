"""Source-bound serial peer-reference report regressions."""

from __future__ import annotations

import json

import pytest

from kicad_tooling.hwrepo.models import DesignLintReport
from tests.serial_peer_reference_multichannel_support import (
    multi_channel_labelled_serial_reference_netlist,
)
from tests.serial_peer_reference_support import report, serial_reference_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


def test_schema_18_round_trips_and_rebuilds_serial_peer_reference_findings() -> None:
    current = report(serial_reference_netlist())

    assert current.schema_version == "60"
    assert current.serial_peer_reference_coverage is not None
    assert current.serial_peer_reference_coverage.candidate_sources is not None
    assert len(current.serial_peer_reference_coverage.candidate_sources) == 1

    restored = DesignLintReport.model_validate_json(current.model_dump_json())

    assert restored.findings == current.findings
    assert restored.serial_peer_reference_coverage == current.serial_peer_reference_coverage


def test_schema_18_round_trips_label_based_serial_reference_findings() -> None:
    current = report(multi_channel_labelled_serial_reference_netlist())

    assert current.serial_peer_reference_coverage is not None
    sources = current.serial_peer_reference_coverage.candidate_sources
    assert sources is not None
    assert len(sources) == 1
    assert sources[0].links == ()
    assert len(sources[0].label_links) == 3

    restored = DesignLintReport.model_validate_json(current.model_dump_json())

    assert restored.findings == current.findings


def test_serial_peer_reference_findings_must_match_retained_source_rows() -> None:
    current = report(serial_reference_netlist())
    payload = json.loads(current.model_dump_json())
    source_pin = payload["serial_peer_reference_coverage"]["candidate_sources"][0][
        "first_reference_domain"
    ]["pins"][0]
    source_pin["function"] = "changed-source-function"

    with pytest.raises(
        ValueError, match="Serial peer-reference findings must match retained source rows"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_19_and_18_require_sources_and_schema_17_keeps_count_compatibility() -> None:
    current = report(serial_reference_netlist())
    for schema_version in ("18", "19"):
        current_payload = json.loads(current.model_dump_json())
        current_payload["schema_version"] = schema_version
        current_payload.pop("protocol_candidate_source_scan", None)
        current_payload["serial_peer_reference_coverage"].pop("candidate_sources")
        with pytest.raises(
            ValueError,
            match="schema v18\\+ requires serial peer-reference candidate sources",
        ):
            DesignLintReport.model_validate_json(json.dumps(current_payload))

    legacy_payload = json.loads(current.model_dump_json())
    legacy_payload["schema_version"] = "17"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    legacy_payload["serial_peer_reference_coverage"].pop("candidate_sources")

    restored_legacy = DesignLintReport.model_validate_json(json.dumps(legacy_payload))

    assert restored_legacy.schema_version == "17"
    assert restored_legacy.serial_peer_reference_coverage is not None
    assert restored_legacy.serial_peer_reference_coverage.candidate_sources is None
