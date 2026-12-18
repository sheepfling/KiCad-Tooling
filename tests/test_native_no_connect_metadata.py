"""Native no-connect flags must not become connected electrical evidence."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.test_native_pin_metadata import _write_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("open_net", (False, True))
def test_no_connect_annotation_cannot_be_assigned_to_signal(tmp_path: Path, open_net: bool) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, '<pin num="1" name="PG" type="output"/>')
    source = path.read_text(encoding="utf-8").replace(
        'pinfunction="PG"/>', 'pinfunction="PG" pintype="output+no_connect"/>'
    )
    if open_net:
        source = source.replace('name="SIGNAL"', 'name="unconnected-(U1-Pad1)"')
    path.write_text(source, encoding="utf-8")
    if open_net:
        observed = read_netlist(path)
        assert not observed.nets
        assert observed.unconnected_nets["unconnected-(U1-Pad1)"] == ("U1.1",)
    else:
        with pytest.raises(ValueError, match="no-connect pin is assigned"):
            read_netlist(path)


@pytest.mark.parametrize("open_net", (False, True))
def test_library_no_connect_type_cannot_be_assigned_to_signal(
    tmp_path: Path, open_net: bool
) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, '<pin num="1" name="PG" type="no_connect"/>')
    if open_net:
        source = path.read_text(encoding="utf-8").replace(
            'name="SIGNAL"', 'name="unconnected-(U1-Pad1)"'
        )
        path.write_text(source, encoding="utf-8")
        assert read_netlist(path).unconnected_nets["unconnected-(U1-Pad1)"] == ("U1.1",)
    else:
        with pytest.raises(ValueError, match="no-connect pin is assigned"):
            read_netlist(path)
