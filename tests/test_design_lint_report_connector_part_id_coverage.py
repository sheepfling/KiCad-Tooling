"""Saved-report replay for connector PART_ID candidate coverage."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import DesignLintReport
from tests.connector_part_id_peer_support import connector_netlist, lint_report

pytestmark = [pytest.mark.connector_lint, pytest.mark.design_lint]


def test_schema_fifty_retains_all_part_id_candidate_decision_facts() -> None:
    report = lint_report(
        connector_netlist(
            symbols={"J1": "Synthetic:PortLeft", "J2": "Synthetic:PortRight"},
            pin_two_nets=("GND", None),
        )
    )

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    sources = coverage.part_id_alias_coverage.candidate_sources
    assert sources is not None
    assert len(sources) == 1
    source = sources[0]
    assert source.part_id == "SYNTHETIC-PORT-001"
    assert tuple(member.reference for member in source.members) == ("J1", "J2")
    assert source.members[0].value == source.members[1].value
    assert source.members[0].footprint == source.members[1].footprint
    assert source.members[0].pins[1].function == source.members[1].pins[1].function
    assert source.members[0].pins[1].electrical_type == source.members[1].pins[1].electrical_type
    assert source.members[0].pins[1].assignments == ("GND",)
    assert source.members[1].pins[1].assignments == ()

    restored = DesignLintReport.model_validate_json(report.model_dump_json())
    assert restored == report


def test_schema_fifty_retains_groups_with_missing_and_differing_pin_metadata() -> None:
    report = lint_report(
        connector_netlist(
            references=("J1", "J2", "J3", "J4"),
            part_ids={"J1": "PORT-A", "J2": "PORT-A", "J3": "PORT-B", "J4": "PORT-B"},
            pin_two_nets=(None, None, None, None),
            pin_functions={
                "J1.1": "Pin_1",
                "J1.2": "Pin_2",
                "J2.1": "Pin_1",
                "J2.2": "RETURN",
                "J3.1": "Pin_1",
                "J3.2": "Pin_2",
                "J4.1": "Pin_1",
            },
        )
    )

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias_coverage = coverage.part_id_alias_coverage
    assert alias_coverage.incomplete_pin_metadata_group_count == 1
    assert alias_coverage.differing_pin_metadata_group_count == 1
    sources = alias_coverage.candidate_sources
    assert sources is not None
    assert tuple(source.part_id for source in sources) == ("PORT-A", "PORT-B")
    assert sources[0].members[1].pins[1].function == "RETURN"
    assert sources[1].members[1].pins[1].function is None


def test_schema_fifty_replays_candidate_metadata_and_rejects_same_count_edits() -> None:
    report = lint_report(
        connector_netlist(
            symbols={"J1": "Synthetic:PortLeft", "J2": "Synthetic:PortRight"},
            pin_two_nets=("GND", "GND"),
        )
    )
    payload = report.model_dump(mode="json")
    source_members = payload["connector_peer_pin_coverage"]["part_id_alias_coverage"][
        "candidate_sources"
    ][0]["members"]
    source_members[1]["pins"][1]["function"] = "RETURN"

    with pytest.raises(ValidationError, match="coverage must match its candidate source rows"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_fifty_requires_candidate_rows_and_schema_forty_nine_remains_readable() -> None:
    report = lint_report(
        connector_netlist(
            symbols={"J1": "Synthetic:PortLeft", "J2": "Synthetic:PortRight"},
        )
    )
    current_payload = report.model_dump(mode="json")
    alias_coverage = current_payload["connector_peer_pin_coverage"]["part_id_alias_coverage"]
    alias_coverage.pop("candidate_sources")

    with pytest.raises(ValidationError, match="requires candidate source rows"):
        DesignLintReport.model_validate_json(json.dumps(current_payload))

    legacy_payload = report.model_dump(mode="json")
    legacy_payload["schema_version"] = "49"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    legacy_payload["connector_peer_pin_coverage"]["part_id_alias_coverage"].pop("candidate_sources")
    restored = DesignLintReport.model_validate_json(json.dumps(legacy_payload))
    assert restored.schema_version == "49"
    assert restored.connector_peer_pin_coverage is not None
    assert restored.connector_peer_pin_coverage.part_id_alias_coverage.candidate_sources is None
