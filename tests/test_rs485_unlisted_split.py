"""Authored RS-485 inventory checks for additional two-leg paths."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.rs485_heuristics import rs485_checks
from tests.electrical_rs485_support import rs485_netlist, rs485_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("mode", ("direct", "split"))
def test_declared_termination_is_not_unlisted(mode: str) -> None:
    spec = rs485_requirement(termination_mode=mode)
    checks = {item.id: item for item in rs485_checks(spec, rs485_netlist(spec))}
    assert checks["rs485/fieldbus/pair/shared/unlisted-split"].status == "PASS"


@pytest.mark.parametrize("variation", ("fitted", "dnp", "branched"))
def test_extra_split_path_requires_inventory(variation: str) -> None:
    spec = rs485_requirement()
    source = rs485_netlist(spec)
    pair = spec.buses[0].pairs[0]
    nets = {
        **source.nets,
        pair.line_1_net: (*source.nets[pair.line_1_net], "R90.1"),
        pair.line_2_net: (*source.nets[pair.line_2_net], "R91.2"),
        "EXTRA_MID": ("R90.2", "R91.1"),
    }
    if variation == "branched":
        nets["EXTRA_MID"] += ("U99.1",)
    source = source.model_copy(
        update={
            "nets": nets,
            "components": {
                **source.components,
                "R90": ComponentContract(value="60R", footprint="Synthetic:R"),
                "R91": ComponentContract(value="60R", footprint="Synthetic:R"),
            },
            "component_symbols": {**source.component_symbols, "R90": "Device:R", "R91": "Device:R"},
            "component_pin_numbers": {
                **source.component_pin_numbers,
                "R90": ("1", "2"),
                "R91": ("1", "2"),
            },
            "dnp_components": (*source.dnp_components, "R91")
            if variation == "dnp"
            else source.dnp_components,
        }
    )
    checks = {item.id: item for item in rs485_checks(spec, source)}
    check = checks["rs485/fieldbus/pair/shared/unlisted-split"]
    assert check.status == ("FAIL" if variation == "fitted" else "PASS")
    if variation == "fitted":
        assert "R90/R91" in check.detail
