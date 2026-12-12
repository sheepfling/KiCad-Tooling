"""Review voltage-labeled pull-ups on native alert and interrupt inputs."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint import candidates, evaluate, fingerprint
from kicad_tooling.hwrepo.design_lint_power_open_drain_voltage_evidence import (
    OpenDrainVoltageCandidate,
)
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from kicad_tooling.hwrepo.power_open_drain_voltage import ALERT_RULE_ID
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.open_drain_control_voltage import (
    open_drain_control_voltage_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.power_lint]


def _alert_link(**kwargs: object) -> NetlistContract:
    kwargs.setdefault("receiver_function", "ALERT_N")
    kwargs.setdefault("signal_net", "ALERT_SIGNAL")
    return open_drain_control_voltage_netlist(**kwargs)


def _findings(source: NetlistContract):
    return tuple(item for item in candidates(source) if item.rule_id == ALERT_RULE_ID)


def _with_second_alert_receiver(source: NetlistContract) -> NetlistContract:
    nets = {name: tuple(pins) for name, pins in source.nets.items()}
    nets["ALERT_SIGNAL"] += ("U3.1",)
    nets["+3V3"] += ("U3.2",)
    nets["GND"] += ("U3.3",)
    components = dict(source.components)
    components["U3"] = ComponentContract(value="Synthetic receiver", footprint="Package:IC")
    symbols = dict(source.component_symbols)
    symbols["U3"] = "Synthetic:Receiver"
    numbers = dict(source.component_pin_numbers)
    numbers["U3"] = ("1", "2", "3")
    functions = dict(source.pin_functions)
    functions.update({"U3.1": "IRQ_N", "U3.2": "VDD", "U3.3": "GND"})
    types = dict(source.pin_electrical_types)
    types.update({"U3.1": "input", "U3.2": "power_in", "U3.3": "power_in"})
    return source.model_copy(
        update={
            "nets": nets,
            "components": components,
            "component_symbols": symbols,
            "component_pin_numbers": numbers,
            "pin_functions": functions,
            "pin_electrical_types": types,
        }
    )


@pytest.mark.design_lint_rule(rule_id=ALERT_RULE_ID)
def test_alert_pullup_voltage_difference_adds_a_distinct_review() -> None:
    (finding,) = _findings(_alert_link())

    assert isinstance(finding, OpenDrainVoltageCandidate)
    assert finding.subject == (
        "U1.1 -> U2.1 on ALERT_SIGNAL: open-collector alert/interrupt pull-up voltage review"
    )
    assert finding.evidence == {
        "signal_net": ("ALERT_SIGNAL",),
        "open_collector_output": ("U1.1: GPIO0 (Synthetic:MCU)",),
        "alert_input": ("U2.1: ALERT_N (Synthetic:Receiver)",),
        "pullup_paths": ("R1 (10000 Ω): ALERT_SIGNAL ↔ +5V",),
        "pullup_rail_label": ("+5V: 5 V",),
        "driver_supply_label": ("+3V3: 3.3 V",),
        "receiver_supply_label": ("+3V3: 3.3 V",),
        "pullup_label_relations": (
            "pullup_higher_than_driver",
            "pullup_higher_than_receiver",
        ),
    }
    assert "absolute maximum" in finding.message
    assert "do not establish actual voltage" in finding.message
    assert "does not require level translation" in finding.message
    assert not tuple(
        item
        for item in candidates(_alert_link())
        if item.rule_id == "power.open_drain_control_input_pullup_voltage_review"
    )


@pytest.mark.design_lint_rule(rule_id=ALERT_RULE_ID)
def test_candidate_rejects_source_evidence_from_a_changed_alert_netlist() -> None:
    (finding,) = _findings(_alert_link())
    assert isinstance(finding, OpenDrainVoltageCandidate)
    stale_netlist = finding.source_evidence.observed.model_copy(
        update={"nets": {**finding.source_evidence.observed.nets, "ALERT_SIGNAL": ("U1.1",)}}
    )

    with pytest.raises(ValueError, match="endpoint must match its current native pin"):
        replace(finding.source_evidence, observed=stale_netlist)


@pytest.mark.design_lint_rule(rule_id=ALERT_RULE_ID)
@pytest.mark.parametrize(
    "source",
    (
        pytest.param(
            _alert_link(pullup_rail="+3V3", driver_rail="+3V3", receiver_rail="+3V3"),
            id="same-rail-labels",
        ),
        pytest.param(_alert_link(resistor_dnp=True), id="unfitted-pullup"),
        pytest.param(_alert_link(extra_pullup_rail="+1V8"), id="ambiguous-pullup-rails"),
        pytest.param(_alert_link(driver_type="open_emitter"), id="different-open-output-type"),
        pytest.param(_alert_link(receiver_function="SDA"), id="i2c-role-is-separate"),
        pytest.param(_alert_link(receiver_function="RESET_N"), id="control-role-is-separate"),
        pytest.param(_alert_link(receiver_type="bidirectional"), id="ambiguous-input-direction"),
        pytest.param(_alert_link(missing_pin_type="U2.3"), id="incomplete-supply-evidence"),
        pytest.param(_alert_link(pullup_rail="PULLUP"), id="unparsed-rail-label"),
        pytest.param(
            _alert_link().model_copy(update={"dnp_components": ("U2",)}),
            id="dnp-receiver",
        ),
        pytest.param(
            _with_second_alert_receiver(_alert_link()),
            id="multiple-alert-endpoints-on-one-net",
        ),
    ),
)
def test_unsupported_or_intentionally_equal_cases_stay_quiet(source: NetlistContract) -> None:
    assert not _findings(source)


@pytest.mark.design_lint_rule(rule_id=ALERT_RULE_ID)
@pytest.mark.parametrize(
    ("pullup_rail", "driver_rail", "receiver_rail", "relation"),
    (
        pytest.param("+3V3", "+5V", "+5V", "pullup_lower_than_driver", id="lower-pullup"),
        pytest.param("+3V3", "+3V3", "+5V", "pullup_lower_than_receiver", id="receiver-only"),
    ),
)
def test_each_endpoint_supply_label_is_compared(
    pullup_rail: str,
    driver_rail: str,
    receiver_rail: str,
    relation: str,
) -> None:
    (finding,) = _findings(
        _alert_link(
            pullup_rail=pullup_rail,
            driver_rail=driver_rail,
            receiver_rail=receiver_rail,
        )
    )
    assert relation in finding.evidence["pullup_label_relations"]


@pytest.mark.design_lint_rule(rule_id=ALERT_RULE_ID)
@pytest.mark.parametrize(
    "function",
    (
        "ALERT",
        "ALERT#",
        "ALERT_N",
        "~{ALERT}",
        "SMBALERT",
        "SMBALERT#",
        "SMBALERT_N",
        "~{SMBALERT}",
        "INT",
        "INT#",
        "INT_N",
        "~{INT}",
        "IRQ",
        "IRQ#",
        "IRQ_N",
        "~{IRQ}",
        "DRDY",
        "DRDY_N",
        "~{DRDY}",
    ),
)
def test_exact_alert_aliases_are_supported_without_substring_matching(function: str) -> None:
    assert len(_findings(_alert_link(receiver_function=function))) == 1
    assert not _findings(_alert_link(receiver_function="ALERTABLE"))


@pytest.mark.design_lint_rule(rule_id=ALERT_RULE_ID)
def test_rule_policy_can_block_disable_or_ignore_exact_finding() -> None:
    source = _alert_link()
    (finding,) = _findings(source)
    review = evaluate("open-drain-alert", coach(source), DesignLintPolicy())
    blocked = evaluate(
        "open-drain-alert",
        coach(source),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=ALERT_RULE_ID,
                    mode="block",
                    reason="Project policy requires review of alert pull-up domains",
                ),
            )
        ),
    )
    disabled = evaluate(
        "open-drain-alert",
        coach(source),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=ALERT_RULE_ID,
                    mode="off",
                    reason="Project documents separate voltage qualification",
                ),
            )
        ),
    )
    ignored = evaluate(
        "open-drain-alert",
        coach(source),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=ALERT_RULE_ID,
                    fingerprint=fingerprint(finding),
                    reason="Exact alert endpoint review disposition",
                ),
            )
        ),
    )

    assert review.status == "REVIEW"
    assert blocked.status == "FAIL"
    assert any(item.mode == "block" for item in blocked.findings if item.rule_id == ALERT_RULE_ID)
    assert any(
        item.disposition == "RULE_OFF"
        for item in disabled.findings
        if item.rule_id == ALERT_RULE_ID
    )
    assert any(
        item.disposition == "IGNORED" for item in ignored.findings if item.rule_id == ALERT_RULE_ID
    )


@pytest.mark.design_lint_rule(rule_id=ALERT_RULE_ID)
def test_fingerprint_is_stable_under_source_mapping_order() -> None:
    source = _alert_link()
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
    (first,) = _findings(source)
    (second,) = _findings(reordered)

    assert first == second
    assert fingerprint(first) == fingerprint(second)
