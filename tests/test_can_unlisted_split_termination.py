"""Project-authored CAN termination inventory checks."""

import pytest

from kicad_tooling.hwrepo.can_termination_contract import can_termination_checks
from tests.electrical_can_support import can_split_termination_requirement, can_termination_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


def test_unlisted_split_path_fails_authored_inventory() -> None:
    spec = can_split_termination_requirement()
    paths = {
        "R4": ("60R", "CAN_H", "CAN_TERM_MID"),
        "R5": ("60R", "CAN_L", "CAN_TERM_MID"),
        "R6": ("60R", "CAN_H", "OTHER_MID"),
        "R7": ("60R", "CAN_L", "OTHER_MID"),
    }
    checks = {
        item.id: item for item in can_termination_checks(spec, can_termination_netlist(paths))
    }
    check = checks["can-termination/fieldbus/unlisted-split"]
    assert check.status == "FAIL"
    assert "R6/R7" in check.detail
    del paths["R6"], paths["R7"]
    checks = {
        item.id: item for item in can_termination_checks(spec, can_termination_netlist(paths))
    }
    assert checks["can-termination/fieldbus/unlisted-split"].status == "PASS"


def test_unlisted_split_dnp_or_branched_path_is_not_credited() -> None:
    spec = can_split_termination_requirement()
    observed = can_termination_netlist(
        {
            "R4": ("60R", "CAN_H", "CAN_TERM_MID"),
            "R5": ("60R", "CAN_L", "CAN_TERM_MID"),
            "R6": ("60R", "CAN_H", "OTHER_MID"),
            "R7": ("60R", "CAN_L", "OTHER_MID"),
        }
    )
    dnp = observed.model_copy(update={"dnp_components": ("R7",)})
    checks = {item.id: item for item in can_termination_checks(spec, dnp)}
    assert checks["can-termination/fieldbus/unlisted-split"].status == "PASS"


def test_legs_from_different_declared_endpoints_do_not_hide_a_cross_path() -> None:
    from kicad_tooling.hwrepo.can_termination_models import (
        CanTerminationEndpointRequirement,
        CanTerminationResistorRequirement,
    )

    spec = can_split_termination_requirement()
    bus = spec.buses[0]
    first = bus.endpoints[0]
    second = CanTerminationEndpointRequirement(
        id="second",
        basis="Synthetic second split endpoint",
        topology="split",
        midpoint_net="SECOND_MID",
        resistors=(
            CanTerminationResistorRequirement(
                reference="R6",
                first_net="CAN_H",
                second_net="SECOND_MID",
                minimum_ohms=54,
                maximum_ohms=66,
            ),
            CanTerminationResistorRequirement(
                reference="R7",
                first_net="CAN_L",
                second_net="SECOND_MID",
                minimum_ohms=54,
                maximum_ohms=66,
            ),
        ),
    )
    spec = spec.model_copy(
        update={"buses": (bus.model_copy(update={"endpoints": (first, second)}),)}
    )
    observed = can_termination_netlist(
        {
            "R4": ("60R", "CAN_H", "CAN_TERM_MID"),
            "R5": ("60R", "CAN_L", "OTHER_MID"),
            "R6": ("60R", "CAN_H", "SECOND_MID"),
            "R7": ("60R", "CAN_L", "CAN_TERM_MID"),
        }
    )
    checks = {item.id: item for item in can_termination_checks(spec, observed)}
    assert checks["can-termination/fieldbus/unlisted-split"].status == "FAIL"
    assert "R4/R7" in checks["can-termination/fieldbus/unlisted-split"].detail
