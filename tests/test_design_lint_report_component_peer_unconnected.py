"""Source-bound report replay for unconnected component-peer findings."""

from __future__ import annotations

import json
from collections.abc import Callable

import pytest

from kicad_tooling.hwrepo.component_peer_pin_report_candidates import (
    unconnected_peer_pin_candidate_from_source,
)
from kicad_tooling.hwrepo.design_lint_finding_identity import finding_fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.component_peer_pin_support import (
    lint_report,
    peer_bidirectional_netlist,
    peer_component_pin_netlist,
    peer_power_output_netlist,
    peer_signal_input_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.evidence_lint]

UNCONNECTED_RULE_IDS = {
    "component.peer_power_output_unconnected",
    "component.peer_signal_output_unconnected",
    "component.peer_signal_input_unconnected",
    "component.peer_bidirectional_pin_unconnected",
}


@pytest.mark.parametrize(
    ("source_factory", "rule_id"),
    (
        pytest.param(
            lambda: peer_power_output_netlist(output_function="Pin_2"),
            "component.peer_power_output_unconnected",
            id="power-output",
        ),
        pytest.param(
            lambda: peer_power_output_netlist(
                output_function="Pin_2",
                symbols={"U1": "Synthetic:ModuleA", "U2": "Synthetic:ModuleB"},
                part_ids={"U1": "shared-module", "U2": "shared-module"},
            ),
            "component.peer_power_output_unconnected",
            id="part-id-peers",
        ),
        pytest.param(
            lambda: peer_component_pin_netlist(
                pin_electrical_types=("output", "output"), pin_function="Pin_2"
            ),
            "component.peer_signal_output_unconnected",
            id="signal-output",
        ),
        pytest.param(
            lambda: peer_signal_input_netlist(input_function="Pin_2"),
            "component.peer_signal_input_unconnected",
            id="signal-input",
        ),
        pytest.param(
            lambda: peer_bidirectional_netlist(pin_function="Pin_2"),
            "component.peer_bidirectional_pin_unconnected",
            id="bidirectional",
        ),
    ),
)
def test_current_report_replays_each_unconnected_peer_finding(
    source_factory: Callable[[], NetlistContract],
    rule_id: str,
) -> None:
    report = lint_report(source_factory())
    coverage = next(item for item in report.component_peer_pin_coverage if item.rule_id == rule_id)
    finding = next(item for item in report.findings if item.rule_id == rule_id)

    assert report.schema_version == "60"
    assert coverage.unconnected_pin_sources is not None
    assert len(coverage.unconnected_pin_sources) == coverage.finding_count == 1
    candidate = unconnected_peer_pin_candidate_from_source(coverage.unconnected_pin_sources[0])
    assert (candidate.rule_id, candidate.subject, candidate.message, candidate.evidence) == (
        finding.rule_id,
        finding.subject,
        finding.message,
        finding.evidence,
    )
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_current_schema_requires_empty_source_rows_for_no_candidate_routes() -> None:
    report = lint_report(peer_power_output_netlist(output_nets=("VOUT", "VOUT")))
    assert report.schema_version == "60"
    for coverage in report.component_peer_pin_coverage:
        if coverage.rule_id in UNCONNECTED_RULE_IDS:
            assert coverage.unconnected_pin_sources == ()

    payload = report.model_dump(mode="json")
    for coverage in payload["component_peer_pin_coverage"]:
        if coverage["rule_id"] in UNCONNECTED_RULE_IDS:
            del coverage["unconnected_pin_sources"]
    with pytest.raises(
        ValueError, match="schema v38 requires component unconnected-peer source rows"
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize("changed_field", ("subject", "message", "evidence"))
def test_saved_finding_must_match_replayed_peer_candidate(changed_field: str) -> None:
    report = lint_report(peer_power_output_netlist(output_function="Pin_2"))
    finding_index = next(
        index
        for index, item in enumerate(report.findings)
        if item.rule_id == "component.peer_power_output_unconnected"
    )
    finding = report.findings[finding_index]
    changed = finding.model_dump()
    if changed_field == "subject":
        changed["subject"] = "U2 pin 2: altered saved subject"
        changed["fingerprint"] = finding_fingerprint(
            rule_id=finding.rule_id,
            subject=changed["subject"],
            evidence=finding.evidence,
        )
    elif changed_field == "message":
        changed["message"] = "Altered saved review guidance."
    else:
        evidence = dict(finding.evidence)
        evidence["pin_function"] = ("different",)
        changed["evidence"] = evidence
        changed["fingerprint"] = finding_fingerprint(
            rule_id=finding.rule_id,
            subject=finding.subject,
            evidence=evidence,
        )
    changed_finding = DesignLintFinding.model_validate(changed)
    payload = report.model_dump(mode="json")
    payload["findings"][finding_index] = changed_finding.model_dump(mode="json")

    with pytest.raises(ValueError, match="must match retained source rows"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_saved_peer_source_must_match_the_report_finding() -> None:
    report = lint_report(peer_power_output_netlist(output_function="Pin_2"))
    payload = json.loads(report.model_dump_json())
    coverage = next(
        item
        for item in payload["component_peer_pin_coverage"]
        if item["rule_id"] == "component.peer_power_output_unconnected"
    )
    coverage["unconnected_pin_sources"][0]["assignments"][0]["nets"] = ["OTHER_RAIL"]

    with pytest.raises(ValueError, match="must match retained source rows"):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_rule_off_disposition_survives_source_replay() -> None:
    report = lint_report(
        peer_power_output_netlist(output_function="Pin_2"),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="component.peer_power_output_unconnected",
                    mode="off",
                    reason="Synthetic project reviews each peer output independently",
                ),
            )
        ),
    )
    finding = next(
        item
        for item in report.findings
        if item.rule_id == "component.peer_power_output_unconnected"
    )
    coverage = next(
        item for item in report.component_peer_pin_coverage if item.rule_id == finding.rule_id
    )

    assert finding.disposition == "RULE_OFF"
    assert coverage.unconnected_pin_sources is not None
    assert len(coverage.unconnected_pin_sources) == 1
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_schema_37_keeps_legacy_count_validation() -> None:
    report = lint_report(peer_power_output_netlist(output_function="Pin_2"))
    payload = report.model_dump(mode="json")
    payload["schema_version"] = "37"
    payload.pop("protocol_candidate_source_scan", None)
    for coverage in payload["component_peer_pin_coverage"]:
        if coverage["rule_id"] in UNCONNECTED_RULE_IDS:
            coverage.pop("unconnected_pin_sources")

    restored = DesignLintReport.model_validate_json(json.dumps(payload))
    assert restored.schema_version == "37"
    assert (
        next(
            item
            for item in restored.component_peer_pin_coverage
            if item.rule_id == "component.peer_power_output_unconnected"
        ).unconnected_pin_sources
        is None
    )
