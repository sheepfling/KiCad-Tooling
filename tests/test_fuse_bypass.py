"""Synthetic fitted resistor bypass paths around a fuse."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.electrical_report_models import ElectricalCheck
from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def bypass_screen(parts=1):
    return FuseBypassScreen(
        maximum_parts=parts, maximum_resistance_ohm=0.5, basis="Synthetic reviewed bypass limit"
    )


def bypass_netlist():
    observed = fuse_netlist()
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": ComponentContract(value="0R2", footprint="Resistor:Test"),
                "R2": ComponentContract(value="0R3", footprint="Resistor:Test"),
            },
            "component_symbols": {**observed.component_symbols, "R1": "Device:R", "R2": "Device:R"},
            "component_pin_numbers": {
                **observed.component_pin_numbers,
                "R1": ("1", "2"),
                "R2": ("1", "2"),
            },
            "nets": {"VIN": ("F1.1", "R1.1"), "MID": ("R1.2", "R2.1"), "FUSED": ("F1.2", "R2.2")},
        }
    )


def bypass_result(observed: NetlistContract, parts: int) -> ElectricalCheck:
    rating = fuse_rating().model_copy(update={"bypass": bypass_screen(parts)})
    checks = component_power_rating_checks(fuse_spec(rating), observed)
    return next(c for c in checks if c.id.endswith("/fuse-resistive-bypass"))


def test_bypass_chain_is_bounded_and_inclusive():
    observed = bypass_netlist()
    assert bypass_result(observed, 1).status == "PASS"
    check = bypass_result(observed, 2)
    assert check.status == "FAIL"
    assert "R1 → R2" in check.detail
    assert (
        bypass_result(observed.model_copy(update={"dnp_components": ("R2",)}), 2).status == "PASS"
    )


def test_bypass_requires_fuse_identity():
    observed = bypass_netlist().model_copy(update={"dnp_components": ("F1",)})
    assert bypass_result(observed, 2).status == "NOT_APPLICABLE"


def test_direct_bridge_is_detected():
    observed = bypass_netlist().model_copy(
        update={
            "nets": {"VIN": ("F1.1", "R1.1"), "FUSED": ("F1.2", "R1.2"), "OTHER": ("R2.1", "R2.2")}
        }
    )
    assert bypass_result(observed, 1).status == "FAIL"


def test_partial_fuse_bridge_cannot_pass():
    source = bypass_netlist().model_copy(
        update={
            "nets": {"VIN": ("F1.1", "R1.1"), "FUSED": ("F1.2",)},
        }
    )
    check = bypass_result(source, 1)
    assert check.status == "NOT_RUN"
    assert "R1" in check.detail
