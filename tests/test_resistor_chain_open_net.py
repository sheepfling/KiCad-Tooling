"""Native singleton open nets must preserve incomplete bridge evidence."""

import pytest

from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.resistor_chain_coverage import incomplete_resistor_bridges
from tests.test_fuse_bypass import bypass_netlist, bypass_result

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_native_open_terminal_does_not_clear_possible_bridge():
    observed = NetlistContract.model_validate(
        {
            **bypass_netlist().model_dump(),
            "nets": {
                "VIN": ("F1.1", "R1.1"),
                "FUSED": ("F1.2",),
                "unconnected-(R1-Pad2)": ("R1.2",),
            },
        }
    )
    assert observed.unconnected_nets["unconnected-(R1-Pad2)"] == ("R1.2",)
    assert bypass_result(observed, 1).status == "NOT_RUN"
    assert incomplete_resistor_bridges(observed, ("VIN", "FUSED"), 1, 0.5, frozenset()) == ("R1",)


def test_ordinary_singleton_net_is_not_treated_as_an_open_terminal():
    observed = bypass_netlist().model_copy(
        update={
            "nets": {
                "VIN": ("F1.1", "R1.1"),
                "FUSED": ("F1.2",),
                "OTHER": ("R1.2",),
            }
        }
    )
    assert bypass_result(observed, 1).status == "PASS"


def test_conflicting_native_open_and_connected_pin_is_inconclusive():
    observed = bypass_netlist().model_copy(
        update={
            "nets": {"VIN": ("F1.1", "R1.1"), "FUSED": ("F1.2", "R1.2")},
            "unconnected_nets": {"unconnected-(R1-Pad2)": ("R1.2",)},
        }
    )
    check = bypass_result(observed, 1)
    assert check.status == "NOT_RUN"
    assert "R1" in check.detail
