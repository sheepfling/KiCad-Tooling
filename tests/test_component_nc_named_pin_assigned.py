"""Deterministic review for assigned component pins named NC."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_component_connected_nc_pin import (
    RULE_ID,
    nc_named_pin_assignment_candidates,
)
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from tests.design_lint_fixtures import coach

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="component.nc_named_pin_assigned"),
]

NETLIST_SHA256 = "a" * 64


def _netlist(
    *,
    function: str = "NC",
    assigned: bool = True,
    dnp: bool = False,
    inventory: tuple[str, ...] = ("1", "2"),
    symbols: dict[str, str] | None = None,
    assignments: tuple[tuple[str, str], ...] = (("NC_ASSIGNED_TEST", "U1.1"),),
) -> NetlistContract:
    symbol_map = {"U1": "Synthetic:TestDevice"} if symbols is None else symbols
    references = tuple(sorted({"U1", *symbol_map}))
    components = {
        reference: ComponentContract(value="Synthetic component", footprint="Synthetic:IC")
        for reference in references
    }
    net_members: dict[str, tuple[str, ...]] = {}
    if assigned:
        net_members = {net: (pin,) for net, pin in assignments}
    return NetlistContract(
        components=components,
        nets=net_members,
        dnp_components=("U1",) if dnp else (),
        component_symbols=symbol_map,
        pin_functions={
            **{f"{reference}.1": function for reference in references},
            **{f"{reference}.2": "SIGNAL" for reference in references},
        },
        pin_electrical_types={
            **{f"{reference}.1": "passive" for reference in references},
            **{f"{reference}.2": "input" for reference in references},
        },
        component_pin_numbers={reference: inventory for reference in references},
    )


def test_nc_named_pin_assignment_uses_source_bound_review() -> None:
    findings = nc_named_pin_assignment_candidates(_netlist(), NETLIST_SHA256)

    assert len(findings) == 1
    finding = findings[0]
    assert finding.rule_id == RULE_ID
    assert finding.subject == "U1.1: NC-named pin is assigned to NC_ASSIGNED_TEST"
    assert finding.evidence == {
        "component_pin": ("U1.1",),
        "native_symbol": ("Synthetic:TestDevice",),
        "native_symbol_function": ("NC",),
        "assigned_net": ("NC_ASSIGNED_TEST",),
        "native_netlist_sha256": (NETLIST_SHA256,),
    }
    assert "NC may mean no internal connection" in finding.message
    assert "does not prove PCB copper continuity" in finding.message


@pytest.mark.parametrize(
    ("source", "digest"),
    (
        pytest.param(_netlist(assigned=False), NETLIST_SHA256, id="open-control"),
        pytest.param(_netlist(function="NC_INPUT"), NETLIST_SHA256, id="other-function"),
        pytest.param(_netlist(function="N/C"), NETLIST_SHA256, id="unrecognized-spelling"),
        pytest.param(_netlist(dnp=True), NETLIST_SHA256, id="dnp-control"),
        pytest.param(_netlist(inventory=("2",)), NETLIST_SHA256, id="missing-pin-inventory"),
        pytest.param(_netlist(symbols={}), NETLIST_SHA256, id="missing-component-identity"),
        pytest.param(
            _netlist(assignments=(("NET_A", "U1.1"), ("NET_B", "U1.1"))),
            NETLIST_SHA256,
            id="ambiguous-net",
        ),
        pytest.param(_netlist(), None, id="missing-native-digest"),
    ),
)
def test_open_and_other_function_controls_stay_quiet(
    source: NetlistContract, digest: str | None
) -> None:
    assert not nc_named_pin_assignment_candidates(source, digest)


def test_candidates_are_stable_under_mapping_reordering() -> None:
    first = _netlist(
        symbols={"U2": "Synthetic:TestDevice", "U1": "Synthetic:TestDevice"},
        assignments=(("NET_Z", "U2.1"), ("NET_A", "U1.1")),
    )
    second = first.model_copy(
        update={
            "nets": dict(reversed(tuple(first.nets.items()))),
            "pin_functions": dict(reversed(tuple(first.pin_functions.items()))),
            "components": dict(reversed(tuple(first.components.items()))),
        }
    )

    left = nc_named_pin_assignment_candidates(first, NETLIST_SHA256)
    right = nc_named_pin_assignment_candidates(second, NETLIST_SHA256)
    assert left == right
    assert tuple(item.subject for item in left) == (
        "U1.1: NC-named pin is assigned to NET_A",
        "U2.1: NC-named pin is assigned to NET_Z",
    )


def test_rule_is_default_off_and_project_can_enable_review() -> None:
    observed = _netlist()
    default_report = evaluate("synthetic-nc-pin", coach(observed), DesignLintPolicy())
    default_findings = [item for item in default_report.findings if item.rule_id == RULE_ID]
    assert len(default_findings) == 1
    assert default_findings[0].mode == "off"
    assert default_findings[0].disposition == "RULE_OFF"
    assert default_report.status == "PASS"

    policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic pinout review explicitly enables this heuristic",
            ),
        )
    )
    review_report = evaluate("synthetic-nc-pin", coach(observed), policy)
    assert review_report.status == "REVIEW"
    review_findings = [item for item in review_report.findings if item.rule_id == RULE_ID]
    assert len(review_findings) == 1
    assert review_findings[0].mode == "review"
    assert review_findings[0].disposition == "OPEN"
