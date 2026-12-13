"""Review unanchored peer connector power inputs with different voltage labels."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_footprint_distinct_voltage_power_input import (
    RULE_ID,
    unanchored_distinct_voltage_power_input_candidates,
)
from kicad_tooling.hwrepo.connector_footprint_peer_pins import (
    scan_connector_footprint_peer_pin_assignments,
)
from kicad_tooling.hwrepo.design_lint_connector_footprint_named_divergence_evidence import (
    ConnectorFootprintNamedDivergenceCandidate,
    ConnectorFootprintNamedDivergenceEvidence,
)
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.connector_footprint_peer_support import lint_report, peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


def _netlist(
    *,
    first_net: str = "+3V3",
    second_net: str = "5V",
    pin_function: str = "BIAS_IN",
    electrical_type: str = "power_in",
    anchor: tuple[str | None, str | None] = ("PORT_A", "PORT_B"),
    dnp: tuple[str, ...] = (),
    part_id: str | None = None,
    incomplete_inventory: bool = False,
    open_pin: str | None = None,
    ambiguous_pin: str | None = None,
) -> NetlistContract:
    return peer_netlist(
        assignments=(anchor, (first_net, second_net)),
        functions=("UART_TX", pin_function),
        electrical_types=("output", electrical_type),
        dnp=dnp,
        part_id=part_id,
        incomplete_inventory=incomplete_inventory,
        open_pin=open_pin,
        ambiguous_pin=ambiguous_pin,
    )


def _enabled_report(source: NetlistContract, mode: str = "review"):
    return lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode=mode,
                    reason="Synthetic fixture explicitly selects the voltage-context prompt.",
                ),
            )
        ),
    )


def distinct_voltage_power_input_rule_ids() -> set[str]:
    return {item.rule_id for item in _enabled_report(_netlist()).findings}


def test_unanchored_peer_power_inputs_add_voltage_context_when_generic_lint_stays_quiet() -> None:
    source = _netlist()
    default_report = lint_report(source)
    default_finding = next(item for item in default_report.findings if item.rule_id == RULE_ID)
    assert default_finding.disposition == "RULE_OFF"
    assert not any(
        item.rule_id == "connector.repeated_pin_function" for item in default_report.findings
    )

    report = _enabled_report(source)
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.disposition == "OPEN"
    assert finding.evidence["assignments"] == ("J1.2=+3V3", "J2.2=5V")
    assert finding.evidence["nominal_voltage_v"] == ("3.3", "5")
    assert finding.evidence["common_anchor_pin_numbers"] == ()
    assert "should not be joined" in finding.message
    assert not any(item.rule_id == "connector.repeated_pin_function" for item in report.findings)


def test_same_voltage_common_anchored_and_unsupported_cases_are_controls() -> None:
    controls = (
        _netlist(second_net="3.3V"),
        _netlist(first_net="+3V3", second_net="+3V3"),
        _netlist(anchor=("PORT_A", "PORT_A")),
        _netlist(first_net="BIAS_A", second_net="BIAS_B"),
        _netlist(first_net="-5V", second_net="-12V"),
        _netlist(pin_function="VDD"),
        _netlist(pin_function="Pin_2"),
        _netlist(pin_function="GND"),
        _netlist(electrical_type="passive"),
        _netlist(electrical_type="power_out"),
        _netlist(dnp=("J2",)),
        _netlist(part_id="SYNTHETIC-DISTINCT-VOLTAGE-001"),
        _netlist(incomplete_inventory=True),
        _netlist(open_pin="J2.2"),
        _netlist(ambiguous_pin="J2.2"),
    )
    for source in controls:
        assert RULE_ID not in {item.rule_id for item in _enabled_report(source).findings}


def test_candidate_replays_current_source_and_rejects_changed_anchor() -> None:
    observed = _netlist()
    scan = scan_connector_footprint_peer_pin_assignments(observed)
    (candidate,) = unanchored_distinct_voltage_power_input_candidates(scan)
    assert isinstance(candidate, ConnectorFootprintNamedDivergenceCandidate)
    assert candidate.source_evidence.divergence.source.observed is observed

    stale = replace(
        candidate.source_evidence.divergence,
        source=replace(
            candidate.source_evidence.divergence.source,
            observed=_netlist(anchor=("PORT_A", "PORT_A")),
        ),
    )
    with pytest.raises(ValueError, match="anchors must match"):
        ConnectorFootprintNamedDivergenceEvidence(divergence=stale, rule_id=RULE_ID)


def test_candidate_is_deterministic_under_mapping_order() -> None:
    source = _netlist()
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
    first = next(item for item in _enabled_report(source).findings if item.rule_id == RULE_ID)
    second = next(item for item in _enabled_report(reordered).findings if item.rule_id == RULE_ID)
    assert (first.fingerprint, first.evidence) == (second.fingerprint, second.evidence)


def test_rule_mode_block_off_and_exact_ignore_are_project_configurable() -> None:
    source = _netlist()
    finding = next(item for item in _enabled_report(source).findings if item.rule_id == RULE_ID)
    assert _enabled_report(source, "block").status == "FAIL"
    off_report = _enabled_report(source, "off")
    assert off_report.status != "FAIL"
    assert next(item for item in off_report.findings if item.rule_id == RULE_ID).disposition == (
        "RULE_OFF"
    )

    ignored = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic fixture selects review mode.",
                ),
            ),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic fixture records intentionally separate input rails.",
                ),
            ),
        ),
    )
    assert any(
        item.rule_id == RULE_ID and item.disposition == "IGNORED" for item in ignored.findings
    )
