"""Ambiguous native peers cannot establish a bounded fanout result."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    "fault", ("control", "duplicate-pin", "inventory", "missing-inventory", "no-connect", "open")
)
def test_fanout_rejects_ambiguous_peer_evidence(fault: str) -> None:
    observed = NetlistContract.model_construct(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "U1")},
        component_pin_numbers={
            "J1": ("1",),
            **(
                {"U1": ("1", "1") if fault == "inventory" else ("1",)}
                if fault != "missing-inventory"
                else {}
            ),
        },
        nets={"A": ("J1.1", "U1.1", "U1.1") if fault == "duplicate-pin" else ("J1.1", "U1.1")},
        pin_electrical_types={"U1.1": "no_connect"} if fault == "no-connect" else {},
        unconnected_nets={"OPEN": ("U1.1",)} if fault == "open" else {},
    )
    rule = PinRelationshipRule(
        id="bound", basis="Synthetic", topology="assigned", pins=("J1.1",), maximum_external_pins=1
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == ("PASS" if fault == "control" else "FAIL")


def test_virtual_power_symbol_does_not_count_as_external_load() -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "PWR1")
        },
        component_symbols={"J1": "Synthetic:Part", "PWR1": "power:GND"},
        component_pin_numbers={"J1": ("1",)},
        nets={"RETURN": ("J1.1", "PWR1.1")},
    )
    rule = PinRelationshipRule(
        id="bound", basis="Synthetic", topology="assigned", pins=("J1.1",), maximum_external_pins=0
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == "PASS"


def test_minimum_fanout_rejects_unknown_additional_peer() -> None:
    observed = NetlistContract(
        components={
            ref: ComponentContract(value="Synthetic", footprint="") for ref in ("J1", "U1")
        },
        component_symbols={ref: "Synthetic:Part" for ref in ("J1", "U1")},
        component_pin_numbers={ref: ("1",) for ref in ("J1", "U1")},
        nets={"A": ("J1.1", "U1.1", "X1.1")},
    )
    rule = PinRelationshipRule(
        id="bound", basis="Synthetic", topology="assigned", pins=("J1.1",), minimum_external_pins=1
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == "FAIL" and "uncertain external identities" in check.detail
