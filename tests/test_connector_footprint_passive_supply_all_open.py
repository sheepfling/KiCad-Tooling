"""Review passive named supply contacts left open across matching connectors."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_footprint_passive_supply_all_open import RULE_ID
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.connector_footprint_peer_support import lint_report, named_power_input_all_open_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def _source(
    *,
    anchor_assignments: tuple[str | None, str | None] = ("GND", "GND"),
    target_assignments: tuple[str | None, str | None] = (None, None),
    function: str = "VCC",
    electrical_type: str = "passive",
    dnp: tuple[str, ...] = (),
    part_id: str | None = None,
    incomplete_inventory: bool = False,
    missing_metadata_pin: str | None = None,
    ambiguous_target: bool = False,
) -> NetlistContract:
    return named_power_input_all_open_netlist(
        anchor_assignments=anchor_assignments,
        target_assignments=target_assignments,
        function=function,
        electrical_type=electrical_type,
        dnp=dnp,
        part_id=part_id,
        incomplete_inventory=incomplete_inventory,
        missing_metadata_pin=missing_metadata_pin,
        ambiguous_target=ambiguous_target,
    )


def _review_policy(mode: str = "review") -> DesignLintPolicy:
    return DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode=mode,
                reason="Synthetic review policy controls passive supply all-open prompts.",
            ),
        )
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_all_open_passive_vcc_contacts_are_reviewed_when_enabled() -> None:
    source = _source()
    default_report = lint_report(source)
    assert default_report.status == "REVIEW", default_report.findings
    default_rule_ids = {item.rule_id for item in default_report.findings}
    assert RULE_ID in default_rule_ids
    assert "connector.repeated_pin_function" in default_rule_ids, default_rule_ids
    assert any(
        item.rule_id == RULE_ID and item.disposition == "RULE_OFF"
        for item in default_report.findings
    )

    report = lint_report(source, _review_policy())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert len(findings) == 1
    finding = findings[0]
    assert (
        finding.subject == "Synthetic two-contact connector [Synthetic:Connector_2x1] pin 2 (VCC)"
    )
    assert finding.evidence["assignments"] == (
        "J1.2=<unassigned>",
        "J2.2=<unassigned>",
    )
    assert finding.evidence["pin_electrical_type"] == ("passive",)
    assert finding.evidence["common_anchor_pin_numbers"] == ("1",)
    assert "may be intentional" in finding.message

    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.passive_supply_all_open_peer_pin_group_count == 1
    assert alias.passive_supply_all_open_finding_count == 1
    assert alias.unanchored_passive_supply_all_open_peer_pin_group_count == 0


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_assigned_or_unanchored_passive_supply_contacts_stay_quiet() -> None:
    controls = (
        _source(target_assignments=("VCC", "VCC")),
        _source(target_assignments=("VCC_A", "VCC_B")),
        _source(anchor_assignments=("GND_A", "GND_B")),
        _source(function="Pin_2"),
        _source(electrical_type="power_in"),
        _source(dnp=("J2",)),
        _source(part_id="SYNTHETIC-PASSIVE-SUPPLY-ALL-OPEN-001"),
        _source(incomplete_inventory=True),
        _source(missing_metadata_pin="J2.2"),
        _source(ambiguous_target=True),
    )
    for source in controls:
        report = lint_report(source, _review_policy())
        assert RULE_ID not in {item.rule_id for item in report.findings}

    unanchored = lint_report(controls[2], _review_policy()).connector_peer_pin_coverage
    assert unanchored is not None
    alias = unanchored.footprint_alias_coverage
    assert alias.passive_supply_all_open_peer_pin_group_count == 1
    assert alias.passive_supply_all_open_finding_count == 0
    assert alias.unanchored_passive_supply_all_open_peer_pin_group_count == 1


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_supply_all_open_is_stable_under_mapping_order() -> None:
    source = _source()
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(source.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(source.pin_electrical_types.items()))),
        }
    )
    first = next(
        item for item in lint_report(source, _review_policy()).findings if item.rule_id == RULE_ID
    )
    second = next(
        item
        for item in lint_report(reordered, _review_policy()).findings
        if item.rule_id == RULE_ID
    )

    assert (first.fingerprint, first.evidence) == (second.fingerprint, second.evidence)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_passive_supply_all_open_obeys_block_off_and_exact_ignore_policy() -> None:
    source = _source()
    finding = next(
        item for item in lint_report(source, _review_policy()).findings if item.rule_id == RULE_ID
    )
    blocked = lint_report(source, _review_policy("block"))
    disabled = lint_report(source, _review_policy("off"))
    ignored = lint_report(
        source,
        DesignLintPolicy(
            rules=_review_policy().rules,
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic project records the passive contact as intentionally unused.",
                ),
            ),
        ),
    )

    assert blocked.status == "FAIL"
    assert disabled.status == "REVIEW"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "RULE_OFF" for item in disabled.findings
    )
    assert ignored.status == "REVIEW"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "IGNORED" for item in ignored.findings
    )
