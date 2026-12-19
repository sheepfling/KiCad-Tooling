"""Review-only lint for named supply pins on explicitly negative rail labels."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.power_rails import (
    explicit_voltage_rail_value,
    negative_voltage_rail_key,
)
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.power_pin_net_roles import (
    SupplyPinNetlistOverrides,
    supply_pin_on_rail_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.component_lint]

RULE_ID = "power.named_supply_pin_on_negative_rail"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_open_supply_pin_cannot_establish_negative_rail_review() -> None:
    source = supply_pin_on_rail_netlist("-5V")
    contradictory = source.model_copy(update={"unconnected_nets": {"open": ("U1.1",)}})
    report = evaluate("synthetic", coach(contradictory), DesignLintPolicy())
    assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.parametrize("reverse", (False, True))
def test_ambiguous_supply_function_cannot_establish_negative_rail_review(reverse: bool) -> None:
    source = supply_pin_on_rail_netlist("-5V")
    entries = (("U1.1", "VDD"), ("u1.1", "GND"))
    source = source.model_copy(
        update={"pin_functions": {"U1.2": "GND", **dict(reversed(entries) if reverse else entries)}}
    )
    report = evaluate("synthetic", coach(source), DesignLintPolicy())
    assert not any(item.rule_id == RULE_ID for item in report.findings)


def _report(rail: str):
    observed = supply_pin_on_rail_netlist(rail)
    return evaluate("synthetic-negative-supply-rail", coach(observed), DesignLintPolicy())


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(("rail", "negative_key"), (("-5V", "5V"), ("V-", "V-")))
def test_named_supply_pin_on_negative_rail_is_reviewed(rail: str, negative_key: str) -> None:
    report = _report(rail)

    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    assert report.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].subject == f"U1.1: VDD pin assigned to {rail}"
    assert findings[0].evidence == {
        "U1.1": ("native_function=VDD", "supply_function_key=vdd"),
        "assigned_net": (rail,),
        "negative_rail_key": (negative_key,),
    }
    assert "do not prove electrical potential" in findings[0].message
    assert "power.pin_function_net_role_conflict" not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("name", "expected"),
    (
        ("-5V", "5V"),
        ("V-", "V-"),
        ("-5.0V", "5V"),
        ("-3V3", "3V3"),
        ("-3.3V", "3V3"),
        ("- 3.3 V", "3V3"),
        ("-1V8", "1V8"),
        ("-2.5V", "2V5"),
        ("-48V", "48V"),
        ("+5V", None),
        ("VEE", None),
        ("V -", None),
        ("V-_EN", None),
        ("--5V", None),
        ("-5V_AUX", None),
        ("NEG_5V", None),
    ),
)
def test_negative_rail_name_recognition_is_narrow(name: str, expected: str | None) -> None:
    assert negative_voltage_rail_key(name) == expected


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("name", "expected"),
    (
        ("+3V3", 3.3),
        ("3.3 V", 3.3),
        ("5.0V", 5.0),
        ("-1V8", -1.8),
        ("-12V", -12.0),
        ("V-", None),
        ("VCC", None),
        ("NEG_5V", None),
        ("--5V", None),
    ),
)
def test_explicit_voltage_values_use_only_the_numeric_rail_vocabulary(
    name: str,
    expected: float | None,
) -> None:
    value = explicit_voltage_rail_value(name)
    assert (None if value is None else float(value)) == expected


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("rail", "function", "options"),
    (
        ("+5V", "VDD", {}),
        ("-5V", "VEE", {}),
        ("-5V", "GND", {}),
        ("-5V", "VDD", {"dnp": True}),
        ("-5V", "VDD", {"assigned": False}),
        ("-5V", "VDD", {"ambiguous": True}),
        ("-CUSTOM", "VDD", {}),
    ),
)
def test_unrecognized_negative_roles_and_nonunique_assignments_are_controls(
    rail: str,
    function: str,
    options: SupplyPinNetlistOverrides,
) -> None:
    overrides: SupplyPinNetlistOverrides = {"function": function, **options}
    report = evaluate(
        "synthetic-negative-supply-rail-control",
        coach(supply_pin_on_rail_netlist(rail, **overrides)),
        DesignLintPolicy(),
    )

    assert RULE_ID not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_negative_rail_review_supports_policy_and_exact_ignore() -> None:
    baseline = _report("-5V")
    finding = next(item for item in baseline.findings if item.rule_id == RULE_ID)
    source = supply_pin_on_rail_netlist("-5V")
    blocked = evaluate(
        "synthetic-negative-supply-rail",
        coach(source),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project explicitly gates this review",
                ),
            )
        ),
    )
    disabled = evaluate(
        "synthetic-negative-supply-rail",
        coach(source),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic project does not use negative named rails",
                ),
            )
        ),
    )
    ignored = evaluate(
        "synthetic-negative-supply-rail",
        coach(source),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic reviewed exception",
                ),
            )
        ),
    )

    assert blocked.status == "FAIL"
    assert disabled.status == "PASS"
    assert ignored.status == "PASS"
    ignored_finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert ignored_finding.disposition == "IGNORED"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_assignment_correction_clears_the_negative_rail_candidate() -> None:
    fault = supply_pin_on_rail_netlist("-5V")
    corrected = supply_pin_on_rail_netlist("+5V")
    fault_report = evaluate("synthetic-negative-supply-rail", coach(fault), DesignLintPolicy())
    corrected_report = evaluate(
        "synthetic-negative-supply-rail", coach(corrected), DesignLintPolicy()
    )

    assert [item.rule_id for item in fault_report.findings].count(RULE_ID) == 1
    assert RULE_ID not in {item.rule_id for item in corrected_report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    "updates",
    (
        {"component_pin_numbers": {}},
        {"components": {}},
        {"component_pin_numbers": {"U1": ("1", "2", "2")}},
        {"nets": {"-5V": ("U1.1", "U1.1"), "GND": ("U1.2",)}},
    ),
)
def test_inconsistent_native_pin_evidence_cannot_establish_negative_rail(
    updates: dict[str, object],
) -> None:
    observed = supply_pin_on_rail_netlist("-5V").model_copy(update=updates)
    report = evaluate("synthetic", coach(observed), DesignLintPolicy())
    assert not any(item.rule_id == RULE_ID for item in report.findings)
