"""Named component power-input reports replay exact source findings."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.component_named_power_input_report_candidates import (
    named_power_input_candidate_from_source,
)
from kicad_tooling.hwrepo.design_lint_finding_identity import candidate_fingerprint
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.component_peer_pin_support import lint_report
from tests.component_peer_power_input_support import (
    NAMED_PEER_POWER_INPUT_ALL_OPEN_RULE_ID,
    NAMED_PEER_POWER_INPUT_DIVERGENCE_RULE_ID,
    NAMED_PEER_POWER_INPUT_OPEN_RULE_ID,
    named_peer_power_input_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]


def _named_report(assignments: tuple[str | None, ...]) -> DesignLintReport:
    return lint_report(
        named_peer_power_input_netlist(assignments=assignments),
        DesignLintPolicy(),
    )


@pytest.mark.parametrize(
    ("rule_id", "assignments"),
    [
        pytest.param(
            NAMED_PEER_POWER_INPUT_DIVERGENCE_RULE_ID,
            ("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B"),
            marks=pytest.mark.design_lint_rule(rule_id=NAMED_PEER_POWER_INPUT_DIVERGENCE_RULE_ID),
        ),
        pytest.param(
            NAMED_PEER_POWER_INPUT_OPEN_RULE_ID,
            ("SYNTHETIC_RAIL_A", None),
            marks=pytest.mark.design_lint_rule(rule_id=NAMED_PEER_POWER_INPUT_OPEN_RULE_ID),
        ),
        pytest.param(
            NAMED_PEER_POWER_INPUT_ALL_OPEN_RULE_ID,
            (None, None),
            marks=pytest.mark.design_lint_rule(rule_id=NAMED_PEER_POWER_INPUT_ALL_OPEN_RULE_ID),
        ),
    ],
)
def test_current_schema_retains_and_replays_named_power_input_sources(
    rule_id: str,
    assignments: tuple[str | None, ...],
) -> None:
    report = _named_report(assignments)
    coverage = next(item for item in report.component_peer_pin_coverage if item.rule_id == rule_id)

    assert report.schema_version == "60"
    assert coverage.named_power_input_sources is not None
    assert len(coverage.named_power_input_sources) == 1
    source = coverage.named_power_input_sources[0]
    assert source.rule_id == rule_id
    assert source.peer_identity == "Lint:NamedPeerPowerInput"
    assert source.electrical_type == "power_in"
    assert tuple(item.reference for item in source.components) == ("U1", "U2")
    assert tuple((item.pin, item.nets, item.function) for item in source.assignments) == tuple(
        (f"U{index}.1", () if net is None else (net,), "BIAS_IN")
        for index, net in enumerate(assignments, start=1)
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


@pytest.mark.design_lint_rule(rule_id=NAMED_PEER_POWER_INPUT_OPEN_RULE_ID)
def test_forged_fingerprint_cannot_hide_changed_named_power_input_finding() -> None:
    report = _named_report(("SYNTHETIC_RAIL_A", None))
    coverage = next(
        item
        for item in report.component_peer_pin_coverage
        if item.rule_id == NAMED_PEER_POWER_INPUT_OPEN_RULE_ID
    )
    assert coverage.named_power_input_sources is not None
    candidate = named_power_input_candidate_from_source(coverage.named_power_input_sources[0])
    forged = replace(candidate, subject="falsified named-peer subject")
    payload = json.loads(report.model_dump_json())
    finding = next(
        item
        for item in payload["findings"]
        if item["rule_id"] == NAMED_PEER_POWER_INPUT_OPEN_RULE_ID
    )
    finding["subject"] = forged.subject
    finding["fingerprint"] = candidate_fingerprint(forged)

    with pytest.raises(
        ValueError,
        match="Named component power-input findings must match retained source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    legacy_payload = json.loads(json.dumps(payload))
    legacy_payload["schema_version"] = "48"
    legacy_payload.pop("protocol_candidate_source_scan", None)
    for item in legacy_payload["component_peer_pin_coverage"]:
        if item["rule_id"] in {
            NAMED_PEER_POWER_INPUT_DIVERGENCE_RULE_ID,
            NAMED_PEER_POWER_INPUT_OPEN_RULE_ID,
            NAMED_PEER_POWER_INPUT_ALL_OPEN_RULE_ID,
        }:
            item["named_power_input_sources"] = None
    legacy = DesignLintReport.model_validate_json(json.dumps(legacy_payload))
    assert legacy.schema_version == "48"


@pytest.mark.design_lint_rule(rule_id=NAMED_PEER_POWER_INPUT_OPEN_RULE_ID)
def test_current_schema_requires_empty_source_rows_for_no_candidate_rules() -> None:
    report = _named_report(("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_A"))
    named_coverage = tuple(
        item
        for item in report.component_peer_pin_coverage
        if item.rule_id
        in {
            NAMED_PEER_POWER_INPUT_DIVERGENCE_RULE_ID,
            NAMED_PEER_POWER_INPUT_OPEN_RULE_ID,
            NAMED_PEER_POWER_INPUT_ALL_OPEN_RULE_ID,
        }
    )
    assert len(named_coverage) == 3
    assert all(item.finding_count == 0 for item in named_coverage)
    assert all(item.named_power_input_sources == () for item in named_coverage)

    payload = json.loads(report.model_dump_json())
    open_coverage = next(
        item
        for item in payload["component_peer_pin_coverage"]
        if item["rule_id"] == NAMED_PEER_POWER_INPUT_OPEN_RULE_ID
    )
    open_coverage["named_power_input_sources"] = None
    with pytest.raises(
        ValueError,
        match="Design-lint schema v49 requires named component power-input source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


@pytest.mark.design_lint_rule(rule_id=NAMED_PEER_POWER_INPUT_ALL_OPEN_RULE_ID)
def test_part_id_named_power_input_source_preserves_peer_identity_facts() -> None:
    report = lint_report(
        named_peer_power_input_netlist(
            references=("U1", "U2"),
            symbols={"U1": "Lint:PeerVariantA", "U2": "Lint:PeerVariantB"},
            part_ids={"U1": "SYNTHETIC-PART", "U2": "SYNTHETIC-PART"},
            assignments=(None, None),
            functions={"U1": "BIAS_IN", "U2": "bias_in"},
        ),
        DesignLintPolicy(),
    )
    coverage = next(
        item
        for item in report.component_peer_pin_coverage
        if item.rule_id == NAMED_PEER_POWER_INPUT_ALL_OPEN_RULE_ID
    )
    assert coverage.named_power_input_sources is not None
    source = coverage.named_power_input_sources[0]
    assert source.peer_identity_basis == "part_id"
    assert source.peer_identity == "SYNTHETIC-PART"
    assert source.peer_symbols == ("Lint:PeerVariantA", "Lint:PeerVariantB")
    assert tuple(item.part_id for item in source.components) == (
        "SYNTHETIC-PART",
        "SYNTHETIC-PART",
    )
    assert tuple(item.function for item in source.assignments) == ("BIAS_IN", "bias_in")
