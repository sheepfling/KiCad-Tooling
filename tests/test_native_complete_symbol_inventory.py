"""Distinguish library inventories from connected-node fallback inventories."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(("library", "complete"), ((True, ("J1",)), (False, ())))
def test_complete_inventory_requires_native_library_pins(
    tmp_path: Path, library: bool, complete: tuple[str, ...]
) -> None:
    parts = (
        '<libparts><libpart lib="Synthetic" part="Port"><pins><pin num="1" name="GND" type="passive"/><pin num="2" name="AUX" type="passive"/></pins></libpart></libparts>'
        if library
        else ""
    )
    path = tmp_path / "netlist.xml"
    path.write_text(
        '<export><components><comp ref="J1"><value>Port</value><libsource lib="Synthetic" part="Port"/></comp></components>'
        + parts
        + '<nets><net name="RETURN"><node ref="J1" pin="1"/></net></nets></export>',
        encoding="utf-8",
    )
    observed = read_netlist(path)
    assert observed.complete_symbol_inventories == complete
    assert observed.component_pin_numbers["J1"] == (("1", "2") if library else ("1",))
