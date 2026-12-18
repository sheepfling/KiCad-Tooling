"""Native pin assignments cannot span multiple electrical nets."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.test_native_pin_metadata import _write_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("conflict", (False, True))
def test_native_pin_cannot_belong_to_two_nets(tmp_path: Path, conflict: bool) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(
        path, '<pin num="1" name="PG" type="output"/><pin num="2" name="EN" type="input"/>'
    )
    source = path.read_text(encoding="utf-8")
    node = '<node ref="U1" pin="1" pinfunction="PG"/>'
    if conflict:
        source = source.replace("</nets>", f'<net name="OTHER">{node}</net></nets>')
    else:
        source = source.replace("</net>", '<node ref="U1" pin="2"/></net>')
    path.write_text(source, encoding="utf-8")
    if conflict:
        with pytest.raises(ValueError, match="assigned to both SIGNAL and OTHER"):
            read_netlist(path)
    else:
        assert read_netlist(path).nets["SIGNAL"] == ("U1.1", "U1.2")


def test_duplicate_native_node_preserves_metadata_conflict_detection(tmp_path: Path) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, '<pin num="1" name="PG" type="output"/>')
    source = path.read_text(encoding="utf-8").replace(
        "</net>", '<node ref="U1" pin="1" pinfunction="EN"/></net>'
    )
    path.write_text(source, encoding="utf-8")
    observed = read_netlist(path)
    assert "U1.1" not in observed.pin_functions
    assert observed.nets["SIGNAL"] == ("U1.1",)


def test_native_node_cannot_extend_known_symbol_inventory(tmp_path: Path) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, '<pin num="1" name="PG" type="output"/>')
    source = path.read_text(encoding="utf-8").replace("</net>", '<node ref="U1" pin="99"/></net>')
    path.write_text(source, encoding="utf-8")
    with pytest.raises(ValueError, match="U1.99 is absent from its symbol pin inventory"):
        read_netlist(path)


def test_native_node_can_supply_inventory_when_symbol_inventory_is_unavailable(
    tmp_path: Path,
) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, "")
    assert read_netlist(path).component_pin_numbers["U1"] == ("1",)


@pytest.mark.parametrize("name", ("", "/", "   "))
def test_native_net_name_cannot_be_empty_after_normalization(tmp_path: Path, name: str) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, '<pin num="1" name="PG" type="output"/>')
    source = path.read_text(encoding="utf-8").replace('name="SIGNAL"', f'name="{name}"')
    path.write_text(source, encoding="utf-8")
    with pytest.raises(ValueError, match="Native net name is empty"):
        read_netlist(path)


@pytest.mark.parametrize("number", ("", " 1", "1 "))
def test_native_node_rejects_malformed_pin_numbers(tmp_path: Path, number: str) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, "")
    source = path.read_text(encoding="utf-8").replace('pin="1"', f'pin="{number}"')
    path.write_text(source, encoding="utf-8")
    with pytest.raises(ValueError, match="invalid pin number"):
        read_netlist(path)
