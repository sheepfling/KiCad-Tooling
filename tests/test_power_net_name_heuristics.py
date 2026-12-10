"""Boundary tests for deterministic rail and return name heuristics."""

from __future__ import annotations

from decimal import Decimal

import pytest

from kicad_tooling.hwrepo.digital_peer_voltage_analysis import nominal_voltage_from_net_name
from kicad_tooling.hwrepo.named_rail_pin_evidence import (
    assigned_named_rail_ic_pins,
    named_rail_pin_evidence_matches_source,
)
from kicad_tooling.hwrepo.named_rail_roles import named_rail_role_clue
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.return_nets import is_return_like_net_name

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.return_path_lint,
]


@pytest.mark.parametrize(
    ("name", "expected"),
    (
        pytest.param("+3V3", Decimal("3.3"), id="exact-rail"),
        pytest.param("POWER/+3V3", Decimal("3.3"), id="qualified-explicit-rail"),
        pytest.param("V24.RX", None, id="voltage-looking-signal"),
        pytest.param("V1_CLK1", None, id="numbered-signal"),
        pytest.param("V2OUT", None, id="voltage-looking-output"),
        pytest.param("SDIO_CMD/3V3", None, id="slash-qualified-signal"),
        pytest.param("EN_VCC", None, id="enable-signal-with-rail-token"),
    ),
)
def test_voltage_name_parser_keeps_signal_lookalikes_out(
    name: str,
    expected: Decimal | None,
) -> None:
    assert nominal_voltage_from_net_name(name) == expected


@pytest.mark.parametrize(
    ("name", "expected"),
    (
        pytest.param("AVSS", True, id="analog-vss"),
        pytest.param("DVSS", True, id="digital-vss"),
        pytest.param("GROUND", True, id="ground-word"),
        pytest.param("AGND_CODEC", True, id="analog-ground-with-suffix"),
        pytest.param("PGND_3V3", True, id="power-ground-with-rail-token"),
        pytest.param("VGND", False, id="virtual-ground-signal"),
        pytest.param("COM", False, id="unqualified-common-signal"),
    ),
)
def test_return_name_parser_keeps_ground_and_signal_roles_bounded(
    name: str,
    expected: bool,
) -> None:
    assert is_return_like_net_name(name) is expected


def test_ground_token_takes_precedence_over_embedded_voltage_token() -> None:
    assert nominal_voltage_from_net_name("PGND_3V3") == Decimal("3.3")
    assert is_return_like_net_name("PGND_3V3")


@pytest.mark.parametrize("name", ("VMOT", "V-"))
def test_exact_symbolic_supply_labels_are_supply_like(name: str) -> None:
    assert named_rail_role_clue(name) == "supply-like"


@pytest.mark.parametrize("name", ("VMOT_EN", "MOTOR_VMOT", "V-EN"))
def test_compound_signal_names_are_not_symbolic_supply_labels(name: str) -> None:
    assert named_rail_role_clue(name) is None


@pytest.mark.parametrize("name", ("VMOT", "V-"))
def test_exact_symbolic_supply_clues_remain_bound_to_observed_ic_pins(name: str) -> None:
    observed = NetlistContract(
        components={"U1": ComponentContract(value="Synthetic IC", footprint="Synthetic:IC")},
        nets={name: ("U1.1",)},
        pin_functions={"U1.1": "VIN"},
        component_pin_numbers={"U1": ("1",)},
    )

    evidence = assigned_named_rail_ic_pins(observed)

    assert len(evidence) == 1
    assert evidence[0].net_name == name
    assert evidence[0].rail_role == "supply-like"
    assert named_rail_pin_evidence_matches_source(observed, evidence[0])


@pytest.mark.parametrize("name", ("VMOT_EN", "MOTOR_VMOT", "V-EN"))
def test_compound_signal_names_do_not_create_named_rail_pin_evidence(name: str) -> None:
    observed = NetlistContract(
        components={"U1": ComponentContract(value="Synthetic IC", footprint="Synthetic:IC")},
        nets={name: ("U1.1",)},
        pin_functions={"U1.1": "VIN"},
        component_pin_numbers={"U1": ("1",)},
    )

    assert not assigned_named_rail_ic_pins(observed)
