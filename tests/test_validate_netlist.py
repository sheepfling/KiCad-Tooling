"""Pytest coverage for deterministic KiCad netlist parsing."""

from collections.abc import MutableMapping
from pathlib import Path
from typing import cast

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.contracts import parse_model_text
from kicad_tooling.hwrepo.models import ContractCoachReport
from kicad_tooling.hwrepo.native_report_parsing import read_netlist_bytes
from kicad_tooling.hwrepo.netlist_contract_models import (
    NativeLibraryName,
    NativeLibraryPartIdentity,
    NativeLibraryPartName,
    NativeLibraryPartPinIndex,
    NativeLibraryPinMetadata,
    NativePinNumber,
)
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
        '<libsource lib=" Synthetic " part="Port"/><units><unit><pins>'
        '<pin num=" 3 "/></pins></unit></units></comp></components>'
        '<libparts><libpart lib="Synthetic " part="Port"><pins>'
        '<pin num=" 1 " name="TX" type="passive"/>'
        '<pin num="2" name="~" type="open_collector"/>'
        '<pin num="3" name="SHIELD" type="input"/>'
        "</pins></libpart></libparts><nets>"
        '<net name="TX"><node ref="J1" pin=" 1 "/></net>'
        '<net name="unconnected-(J1-SHIELD-Pad3)"><node ref="J1" pin="3"/>'
        "</net></nets></export>",
        encoding="utf-8",
    )

    observed = read_netlist(path)

    assert observed.component_pin_numbers["J1"] == ("1", "2", "3")
    assert observed.component_symbols == {"J1": "Synthetic:Port"}
    assert observed.nets == {"TX": ("J1.1",)}
    assert observed.unconnected_nets == {"unconnected-(J1-SHIELD-Pad3)": ("J1.3",)}
    assert observed.pin_functions == {"J1.1": "TX", "J1.3": "SHIELD"}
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


def test_read_netlist_keeps_components_when_library_identity_is_missing(tmp_path: Path) -> None:
    path = tmp_path / "missing-library-identity.xml"
    path.write_text(
        '<export><components><comp ref="U1"><value>Synthetic</value>'
        '<libsource lib=" " part="Port"/></comp></components>'
        '<libparts><libpart lib="" part="Port"><pins>'
        '<pin num="1" name="DATA" type="input"/>'
        "</pins></libpart></libparts><nets></nets></export>",
        encoding="utf-8",
    )

    observed = read_netlist(path)

    assert tuple(observed.components) == ("U1",)
    assert not observed.component_symbols
    assert not observed.component_pin_numbers
    assert not observed.pin_functions
    assert not observed.pin_electrical_types


def test_read_netlist_rejects_duplicate_component_references_before_indexing() -> None:
    source = (
        b'<export><components><comp ref="U1"><value>first</value></comp>'
        b'<comp ref="U1"><value>second</value></comp></components><nets/></export>'
    )

    with pytest.raises(ValueError, match="Duplicate reference in netlist"):
        read_netlist_bytes(source)


def test_native_library_part_pin_index_names_identity_and_freezes_pin_metadata() -> None:
    identity = NativeLibraryPartIdentity(
        library_name=NativeLibraryName("Synthetic"),
        part_name=NativeLibraryPartName("Port"),
    )
    source = {
        NativePinNumber(" 1 "): NativeLibraryPinMetadata(
            function="TX",
            electrical_type="passive",
        )
    }
    index = NativeLibraryPartPinIndex(pins_by_number=source)

    source[NativePinNumber("2")] = NativeLibraryPinMetadata(function="RX")

    assert identity.library_name == "Synthetic"
    assert identity.part_name == "Port"
    assert identity == NativeLibraryPartIdentity(
        library_name=NativeLibraryName(" Synthetic "),
        part_name=NativeLibraryPartName("Port "),
    )
    assert index.pin_numbers == ("1",)
    assert index.pins_by_number[NativePinNumber("1")].function == "TX"
    assert {identity: index}[
        NativeLibraryPartIdentity(
            library_name=NativeLibraryName("Synthetic"),
            part_name=NativeLibraryPartName("Port"),
        )
    ] is index
    writable_view = cast(
        MutableMapping[NativePinNumber, NativeLibraryPinMetadata],
        index.pins_by_number,
    )
    with pytest.raises(TypeError):
        writable_view[NativePinNumber("2")] = NativeLibraryPinMetadata(function="RX")
    assert parse_model_text(index.model_dump_json(), NativeLibraryPartPinIndex) == index

    with pytest.raises(ValidationError):
        NativeLibraryPartIdentity(
            library_name=NativeLibraryName(" "),
            part_name=NativeLibraryPartName("Port"),
        )
    with pytest.raises(ValidationError):
        NativeLibraryPartIdentity(
            library_name=NativeLibraryName("Synthetic"),
            part_name=NativeLibraryPartName(""),
        )
    with pytest.raises(ValidationError):
        NativeLibraryPartPinIndex(
            pins_by_number={NativePinNumber(""): NativeLibraryPinMetadata(function="RX")}
        )
