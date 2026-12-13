"""Pytest coverage for deterministic KiCad netlist parsing."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.models import ContractCoachReport
from kicad_tooling.validate import read_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.rule_gate_integrity,
]


def test_read_netlist_retains_unconnected_and_unnamed_symbol_pin_numbers(
    tmp_path: Path,
) -> None:
    path = tmp_path / "connector-pins.xml"
    path.write_text(
        '<export><components><comp ref="J1"><value>Synthetic</value>'
        '<libsource lib="Synthetic" part="Port"/></comp></components>'
        '<libparts><libpart lib="Synthetic" part="Port"><pins>'
        '<pin num="1" name="TX" type="passive"/>'
        '<pin num="2" name="~" type="open_collector"/>'
        '<pin num="3" name="SHIELD" type="input"/>'
        "</pins></libpart></libparts><nets>"
        '<net name="TX"><node ref="J1" pin="1"/></net>'
        '<net name="unconnected-(J1-SHIELD-Pad3)"><node ref="J1" pin="3"/>'
        "</net></nets></export>",
        encoding="utf-8",
    )

    observed = read_netlist(path)

    assert observed.component_pin_numbers["J1"] == ("1", "2", "3")
    assert observed.nets == {"TX": ("J1.1",)}
    assert observed.unconnected_nets == {"unconnected-(J1-SHIELD-Pad3)": ("J1.3",)}
    assert observed.pin_electrical_types == {
        "J1.1": "passive",
        "J1.2": "open_collector",
        "J1.3": "input",
    }

    report = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="native-unconnected-roundtrip",
        observed=observed,
    )
    assert parse_model_text(report.model_dump_json(), ContractCoachReport) == report


def test_read_netlist_accepts_symbolic_pin_numbers_from_native_export(
    tmp_path: Path,
) -> None:
    path = tmp_path / "symbolic-pin-numbers.xml"
    path.write_text(
        '<export><components><comp ref="J2"><value>Synthetic connector</value>'
        '<libsource lib="Synthetic" part="Port"/></comp></components>'
        '<libparts><libpart lib="Synthetic" part="Port"><pins>'
        '<pin num="P$1" name="GND" type="passive"/>'
        '<pin num="P$2" name="VBUS" type="power_in"/>'
        "</pins></libpart></libparts><nets>"
        '<net name="GND"><node ref="J2" pin="P$1"/></net>'
        '<net name="VBUS"><node ref="J2" pin="P$2"/></net>'
        "</nets></export>",
        encoding="utf-8",
    )

    observed = read_netlist(path)

    assert observed.component_pin_numbers["J2"] == ("P$1", "P$2")
    assert observed.nets == {
        "GND": ("J2.P$1",),
        "VBUS": ("J2.P$2",),
    }
    assert observed.pin_functions == {
        "J2.P$1": "GND",
        "J2.P$2": "VBUS",
    }
    assert observed.pin_electrical_types == {
        "J2.P$1": "passive",
        "J2.P$2": "power_in",
    }
