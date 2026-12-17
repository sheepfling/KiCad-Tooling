"""Synthetic upstream fuse bypass controls."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from tests.test_fuse_bypass import bypass_screen
from tests.test_fuse_interrupting import fuse_rating, fuse_spec
from tests.test_fuse_selectivity import selectivity, selectivity_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def upstream_bypass_netlist():
    observed = selectivity_netlist()
    return observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": ComponentContract(value="0R1", footprint="R:Test"),
            },
            "component_symbols": {**observed.component_symbols, "R1": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R1": ("1", "2")},
            "nets": {
                **observed.nets,
                "SOURCE": ("F2.1", "R1.1"),
                "VIN": ("F2.2", "F1.1", "R1.2"),
            },
        }
    )


def upstream_result(observed):
    rating = fuse_rating().model_copy(
        update={"selectivity": selectivity(), "bypass": bypass_screen()}
    )
    checks = component_power_rating_checks(fuse_spec(rating), observed)
    return next(c for c in checks if c.id.endswith("/upstream-fuse-resistive-bypass"))


def test_upstream_bypass_and_fitted_control():
    observed = upstream_bypass_netlist()
    assert upstream_result(observed).status == "FAIL"
    assert upstream_result(observed.model_copy(update={"dnp_components": ("R1",)})).status == "PASS"


def test_upstream_bypass_requires_mapped_path():
    observed = upstream_bypass_netlist().model_copy(update={"dnp_components": ("F2",)})
    assert upstream_result(observed).status == "NOT_APPLICABLE"


def test_incomplete_upstream_bridge_cannot_pass():
    observed = upstream_bypass_netlist().model_copy(
        update={"nets": {"SOURCE": ("F2.1", "R1.1"), "VIN": ("F2.2", "F1.1"), "FUSED": ("F1.2",)}}
    )
    check = upstream_result(observed)
    assert check.status == "NOT_RUN"
    assert "R1" in check.detail
    assert upstream_result(observed.model_copy(update={"dnp_components": ("R1",)})).status == "PASS"
