"""Bounded review for open named active pins on singleton IC symbols."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_components_unreviewed_open_active_pin import (
    RULE_ID,
    unreviewed_open_named_active_pin_candidates,
)
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.design_lint_fixtures import coach

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
]

NETLIST_SHA256 = "a" * 64


def _netlist(
    *,
    reference: str = "U1",
    symbol: str = "Synthetic:Controller",
    function: str | None = "DEBUG_IN",
    electrical_type: str = "input",
    connected: bool = False,
    dnp: bool = False,
    repeat_symbol: bool = False,
    candidate_pin_in_inventory: bool = True,
) -> NetlistContract:
    refs = (reference, "U2") if repeat_symbol else (reference,)
    components = {
        ref: ComponentContract(value="Synthetic controller", footprint="Synthetic:IC")
        for ref in refs
    }
    component_symbols = {ref: symbol for ref in refs}
    component_pin_numbers = {
        ref: (("1", "2") if candidate_pin_in_inventory else ("2",)) for ref in refs
    }
    pin_functions = {
        **{f"{ref}.1": function for ref in refs},
        **{f"{ref}.2": "DEBUG_OUT" for ref in refs},
    }
    pin_electrical_types = {
        **{f"{ref}.1": electrical_type for ref in refs},
        **{f"{ref}.2": "output" for ref in refs},
    }
    nets = {"DEBUG_BUS": tuple(f"{ref}.2" for ref in refs)}
    if connected:
        nets["DEBUG_INPUT"] = (f"{reference}.1",)
    return NetlistContract(
        components=components,
        nets=nets,
        component_symbols=component_symbols,
        component_pin_numbers=component_pin_numbers,
        pin_functions={key: value for key, value in pin_functions.items() if value is not None},
        pin_electrical_types=pin_electrical_types,
        dnp_components=(reference,) if dnp else (),
    )


def _findings(source: NetlistContract, digest: str | None = NETLIST_SHA256):
    return unreviewed_open_named_active_pin_candidates(source, digest)


def _report(source: NetlistContract, *, mode: str | None = None):
    policy = DesignLintPolicy()
    if mode is not None:
        policy = DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode=mode,
                    reason="Synthetic fixture selects the named active-pin review policy",
                ),
            )
        )
    return evaluate("synthetic-open-active-pin", coach(source), policy)


def test_named_open_active_pin_gets_source_bound_review_evidence() -> None:
    findings = _findings(_netlist())

    assert len(findings) == 1
    finding = findings[0]
    assert finding.rule_id == RULE_ID
    assert finding.subject == "U1.1: open named active pin lacks a reviewed disposition"
    assert finding.evidence == {
        "component_pin": ("U1.1",),
        "native_symbol": ("Synthetic:Controller",),
        "native_electrical_type": ("input",),
        "native_symbol_function": ("DEBUG_IN",),
        "assigned_nets": (),
        "native_netlist_sha256": (NETLIST_SHA256,),
    }
    assert "does not prove the pin's board role" in finding.message
    assert "PCB copper continuity" in finding.message


@pytest.mark.parametrize(
    ("source", "digest"),
    (
        pytest.param(_netlist(connected=True), NETLIST_SHA256, id="assigned-control"),
        pytest.param(_netlist(dnp=True), NETLIST_SHA256, id="dnp-control"),
        pytest.param(_netlist(reference="J1"), NETLIST_SHA256, id="connector-control"),
        pytest.param(_netlist(reference="Q1"), NETLIST_SHA256, id="non-ic-reference-control"),
        pytest.param(_netlist(repeat_symbol=True), NETLIST_SHA256, id="peer-symbol-control"),
        pytest.param(_netlist(function="Pin_1"), NETLIST_SHA256, id="generic-function-control"),
        pytest.param(_netlist(function="1"), NETLIST_SHA256, id="numeric-function-control"),
        pytest.param(_netlist(function=None), NETLIST_SHA256, id="missing-function-control"),
        pytest.param(_netlist(function="VDD"), NETLIST_SHA256, id="supply-control"),
        pytest.param(_netlist(function="GND"), NETLIST_SHA256, id="return-control"),
        pytest.param(_netlist(function="SHIELD"), NETLIST_SHA256, id="shield-control"),
        pytest.param(_netlist(electrical_type="passive"), NETLIST_SHA256, id="passive-control"),
        pytest.param(_netlist(electrical_type="power_in"), NETLIST_SHA256, id="power-in-control"),
        pytest.param(_netlist(electrical_type="power_out"), NETLIST_SHA256, id="power-out-control"),
        pytest.param(_netlist(electrical_type="free"), NETLIST_SHA256, id="free-control"),
        pytest.param(
            _netlist(electrical_type="unspecified"), NETLIST_SHA256, id="unspecified-control"
        ),
        pytest.param(
            _netlist(candidate_pin_in_inventory=False),
            NETLIST_SHA256,
            id="candidate-pin-not-in-inventory-control",
        ),
        pytest.param(_netlist(), None, id="missing-native-digest-control"),
    ),
)
def test_out_of_scope_or_incomplete_source_cases_are_quiet(
    source: NetlistContract,
    digest: str | None,
) -> None:
    assert _findings(source, digest) == ()


def test_default_is_off_and_project_can_enable_review_or_block() -> None:
    source = _netlist()

    disabled = _report(source)
    assert disabled.status == "PASS"
    assert [(item.rule_id, item.disposition) for item in disabled.findings] == [
        (RULE_ID, "RULE_OFF")
    ]

    review = _report(source, mode="review")
    assert review.status == "REVIEW"
    finding = next(item for item in review.findings if item.rule_id == RULE_ID)

    blocked = _report(source, mode="block")
    assert blocked.status == "FAIL"
    assert any(item.rule_id == RULE_ID for item in blocked.findings)

    ignored = evaluate(
        "synthetic-open-active-pin",
        coach(source),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic review policy is enabled",
                ),
            ),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic approved no-connect disposition",
                ),
            ),
        ),
    )
    assert ignored.status == "PASS"
    assert any(
        item.rule_id == RULE_ID and item.disposition == "IGNORED" for item in ignored.findings
    )


def test_candidates_are_stable_under_native_mapping_reordering() -> None:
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

    original = _findings(source)
    changed = _findings(reordered)
    assert [(fingerprint(item), item.evidence) for item in changed] == [
        (fingerprint(item), item.evidence) for item in original
    ]
