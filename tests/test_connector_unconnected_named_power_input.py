"""Review open connector power-input pins with meaningful custom functions."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_unconnected_named_power_input import (
    UnconnectedNamedPowerInputCandidate,
    unconnected_named_power_input_candidates,
    unconnected_named_power_input_connector_pins,
)
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_policy_models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.connector_unconnected_named_power_input import (
    named_power_input_netlist,
)

RULE_ID = "connector.unconnected_named_power_input"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _report(
    source: NetlistContract,
    policy: DesignLintPolicy | None = None,
):
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-named-power-input-open",
        observed=source,
        netlist_sha256="a" * 64,
    )
    return evaluate(coach.project_id, coach, policy or DesignLintPolicy())


def test_custom_named_native_power_input_open_adds_the_missing_review() -> None:
    source = named_power_input_netlist(function="USB_VBUS")
    (candidate,) = unconnected_named_power_input_candidates(source)
    finding = next(item for item in _report(source).findings if item.rule_id == RULE_ID)

    assert isinstance(candidate, UnconnectedNamedPowerInputCandidate)
    candidate.source_evidence.validate_current_source()
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence == {
        "J1.1": (),
        "native_pin_function": ("USB_VBUS",),
        "pin_electrical_type": ("power_in",),
        "symbol": ("Synthetic:Port",),
    }
    baseline_findings = {
        item.rule_id for item in _report(source).findings if item.rule_id != RULE_ID
    }
    assert "connector.unconnected_power_input" not in baseline_findings
    assert "connector.unconnected_supply_pin" not in baseline_findings
    assert "connector.unconnected_return_pin" not in baseline_findings
    assert "intentionally open" in finding.message


def test_explicitly_open_input_is_reviewed_despite_net_assignment() -> None:
    source = named_power_input_netlist(assigned=True)
    contradictory = source.model_copy(update={"unconnected_nets": {"open": ("j1.1",)}})
    assert not unconnected_named_power_input_candidates(source)
    assert len(unconnected_named_power_input_candidates(contradictory)) == 1


@pytest.mark.parametrize("reverse", (False, True))
def test_duplicate_power_type_cannot_establish_open_input(reverse: bool) -> None:
    source = named_power_input_netlist(function="USB_VBUS")
    types = dict(source.pin_electrical_types)
    types["j1.1"] = types["J1.1"]
    if reverse:
        types = dict(reversed(tuple(types.items())))
    assert unconnected_named_power_input_candidates(source)
    assert not unconnected_named_power_input_candidates(
        source.model_copy(update={"pin_electrical_types": types})
    )


@pytest.mark.parametrize(
    "source",
    (
        pytest.param(named_power_input_netlist(assigned=True), id="assigned"),
        pytest.param(named_power_input_netlist(dnp=True), id="dnp"),
        pytest.param(named_power_input_netlist(electrical_type="passive"), id="not-power-in"),
        pytest.param(named_power_input_netlist(function="Pin_1"), id="generic-owned-elsewhere"),
        pytest.param(named_power_input_netlist(function="VBUS"), id="known-supply-owned-elsewhere"),
        pytest.param(named_power_input_netlist(function="GND"), id="return-owned-elsewhere"),
        pytest.param(named_power_input_netlist(function="SHIELD"), id="shield"),
        pytest.param(named_power_input_netlist(connector=False), id="non-connector"),
        pytest.param(named_power_input_netlist(inventory=()), id="missing-pin-inventory"),
    ),
)
def test_native_and_classified_controls_stay_outside_the_new_rule(
    source: NetlistContract,
) -> None:
    assert RULE_ID not in {item.rule_id for item in _report(source).findings}


def test_casefold_ambiguous_symbol_identity_does_not_create_a_candidate() -> None:
    source = named_power_input_netlist().model_copy(
        update={
            "component_symbols": {
                "J1": "Synthetic:Port",
                "j1": "Synthetic:OtherPort",
            }
        }
    )

    assert not unconnected_named_power_input_connector_pins(source)


def test_native_generic_and_recognized_supply_opens_keep_their_existing_rules() -> None:
    generic = _report(named_power_input_netlist(function="Pin_1"))
    supply = _report(named_power_input_netlist(function="VBUS"))

    assert "connector.unconnected_power_input" in {item.rule_id for item in generic.findings}
    assert "connector.unconnected_supply_pin" in {item.rule_id for item in supply.findings}


def test_rule_policy_can_disable_block_or_ignore_the_exact_open_pin() -> None:
    source = named_power_input_netlist()
    review = DesignLintRuleOverride(
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic project wants open custom power-input pins reviewed.",
    )
    finding = next(
        item
        for item in _report(source, DesignLintPolicy(rules=(review,))).findings
        if item.rule_id == RULE_ID
    )
    blocked = _report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic gate blocks unresolved connector power inputs.",
                ),
            )
        ),
    )
    ignored = _report(
        source,
        DesignLintPolicy(
            rules=(review,),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic review confirms this custom contact is intentionally open.",
                ),
            ),
        ),
    )
    disabled = _report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic project has no open custom connector input.",
                ),
            )
        ),
    )

    assert blocked.status == "FAIL"
    assert next(item for item in blocked.findings if item.rule_id == RULE_ID).disposition == "OPEN"
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )
    assert (
        next(item for item in disabled.findings if item.rule_id == RULE_ID).disposition
        == "RULE_OFF"
    )


def test_source_evidence_rejects_changed_assignments_and_selection_is_stable() -> None:
    first = named_power_input_netlist()
    assigned = named_power_input_netlist(assigned=True)
    (candidate,) = unconnected_named_power_input_candidates(first)
    with pytest.raises(ValueError, match="current native netlist"):
        replace(candidate.source_evidence, observed=assigned)

    second = first.model_copy(
        update={
            "components": {
                **first.components,
                "J2": first.components["J1"],
            },
            "nets": {},
            "component_symbols": {"J1": "Synthetic:Port", "J2": "Synthetic:PortAlias"},
            "pin_functions": {"J1.1": "USB_VBUS", "J2.1": "UART_POWER"},
            "pin_electrical_types": {"J1.1": "power_in", "J2.1": "power_in"},
            "component_pin_numbers": {"J1": ("1",), "J2": ("1",)},
        }
    )
    reordered = second.model_copy(
        update={
            "components": dict(reversed(tuple(second.components.items()))),
            "nets": dict(reversed(tuple(second.nets.items()))),
            "component_symbols": dict(reversed(tuple(second.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(second.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(second.pin_electrical_types.items()))),
            "component_pin_numbers": dict(reversed(tuple(second.component_pin_numbers.items()))),
        }
    )
    assert unconnected_named_power_input_connector_pins(second) == (
        unconnected_named_power_input_connector_pins(reordered)
    )
    candidates = unconnected_named_power_input_candidates(second)
    assert tuple(item.source_evidence.pin.pin for item in candidates) == ("J1.1", "J2.1")
