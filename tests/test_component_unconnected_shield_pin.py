"""Review heuristic for unassigned component shield pins."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from tests.component_peer_pin_support import peer_power_output_netlist
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.component_shield_pins import component_shield_pin_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]

RULE_ID = "component.unconnected_shield_pin"


def _report(source, policy: DesignLintPolicy | None = None):
    return evaluate("synthetic-component-shield-pin", coach(source), policy or DesignLintPolicy())


def test_open_native_shield_function_is_a_review_with_exact_evidence() -> None:
    report = _report(component_shield_pin_netlist())

    assert report.status == "REVIEW"
    assert len(report.findings) == 1
    finding = report.findings[0]
    assert finding.rule_id == RULE_ID
    assert finding.subject == "U1.1: SHIELD"
    assert finding.evidence == {
        "symbol": ("Synthetic:ShieldInterface",),
        "pin_electrical_type": ("passive",),
        "U1.1": (),
        "native_pin_function": ("SHIELD",),
    }
    assert finding.mode == "review"
    assert "does not establish which domain" in finding.message


def test_contradictory_shield_assignment_is_not_an_open_finding() -> None:
    source = component_shield_pin_netlist(connected=True)
    contradictory = source.model_copy(update={"unconnected_nets": {"open": ("u1.1",)}})
    assert RULE_ID not in {item.rule_id for item in _report(contradictory).findings}
    assert RULE_ID not in {item.rule_id for item in _report(source).findings}


@pytest.mark.parametrize(
    "source",
    (
        pytest.param(component_shield_pin_netlist(connected=True), id="assigned"),
        pytest.param(component_shield_pin_netlist(dnp=("U1",)), id="dnp"),
        pytest.param(component_shield_pin_netlist(reference="J1"), id="connector"),
        pytest.param(
            component_shield_pin_netlist(pin_inventory=("2",)), id="pin-missing-from-inventory"
        ),
        pytest.param(component_shield_pin_netlist(include_symbol=False), id="symbol-missing"),
        pytest.param(
            component_shield_pin_netlist(include_electrical_type=False), id="type-missing"
        ),
        pytest.param(component_shield_pin_netlist(function="SHIELD_RETURN"), id="compound-role"),
        pytest.param(component_shield_pin_netlist(function="Pin_1"), id="generic-role"),
    ),
)
def test_assigned_or_ambiguous_cases_do_not_emit_the_shield_rule(source) -> None:
    assert RULE_ID not in {item.rule_id for item in _report(source).findings}


@pytest.mark.parametrize("function", ("SHIELD", "Shield1", "chassis", "EARTH", "FG2"))
def test_bounded_shield_function_aliases_are_reviewed(function: str) -> None:
    report = _report(component_shield_pin_netlist(function=function))

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.evidence["native_pin_function"] == (function,)


def test_project_can_block_ignore_or_disable_the_review() -> None:
    source = component_shield_pin_netlist()
    finding = next(item for item in _report(source).findings if item.rule_id == RULE_ID)

    blocked = _report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project requires a disposition for open shield pins",
                ),
            )
        ),
    )
    assert blocked.status == "FAIL"

    ignored = _report(
        source,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic assembly intentionally isolates this shield contact",
                ),
            )
        ),
    )
    assert ignored.status == "PASS"
    assert ignored.findings[0].disposition == "IGNORED"

    disabled = _report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic project disables this review prompt",
                ),
            )
        ),
    )
    assert disabled.status == "PASS"
    assert disabled.findings[0].disposition == "RULE_OFF"


def test_peer_power_output_rule_owns_duplicate_open_shield_pin() -> None:
    report = _report(peer_power_output_netlist(output_function="SHIELD"))

    assert {item.rule_id for item in report.findings} == {"component.peer_power_output_unconnected"}


def test_shield_rule_remains_available_when_peer_power_output_rule_is_off() -> None:
    report = _report(
        peer_power_output_netlist(output_function="SHIELD"),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id="component.peer_power_output_unconnected",
                    mode="off",
                    reason="Synthetic project manages each output independently",
                ),
            )
        ),
    )

    assert RULE_ID in {item.rule_id for item in report.findings}
    assert "component.peer_power_output_unconnected" in {item.rule_id for item in report.findings}


def test_candidate_order_and_fingerprint_are_mapping_order_stable() -> None:
    source = component_shield_pin_netlist()
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(source.pin_electrical_types.items()))),
        }
    )

    first = next(item for item in _report(source).findings if item.rule_id == RULE_ID)
    second = next(item for item in _report(reordered).findings if item.rule_id == RULE_ID)
    assert (first.fingerprint, first.evidence) == (second.fingerprint, second.evidence)


@pytest.mark.parametrize(
    "changes",
    [
        {"pin_functions": {"U1.1": "SHIELD", "u1.1": "CHASSIS"}},
        {"pin_electrical_types": {"U1.1": "passive", "u1.1": "power_in"}},
        {"component_pin_numbers": {"U1": ("1", "1", "2")}},
        {"component_symbols": {"U1": "Synthetic:A", "u1": "Synthetic:B"}},
    ],
)
def test_shield_open_requires_unambiguous_native_metadata(changes):
    source = component_shield_pin_netlist().model_copy(update=changes)
    assert RULE_ID not in {item.rule_id for item in _report(source).findings}


def test_shield_candidate_rejects_changed_native_source():
    from dataclasses import replace

    from kicad_tooling.hwrepo.component_unconnected_shield_pins import (
        unconnected_component_shield_pins,
    )
    from kicad_tooling.hwrepo.design_lint_component_shield_candidate_evidence import (
        ComponentShieldPinCandidate,
    )

    observed = component_shield_pin_netlist()
    pin = unconnected_component_shield_pins(observed)[0]
    candidate = ComponentShieldPinCandidate.from_source_evidence(
        pin, observed=observed, subject="U1.1: SHIELD", message="Synthetic review"
    )
    with pytest.raises(ValueError, match="current native source"):
        replace(candidate, observed=component_shield_pin_netlist(connected=True))
