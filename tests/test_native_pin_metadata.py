"""Native pin metadata must not depend on XML record order."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


def _write_netlist(path: Path, pins: str, parts: str = "") -> None:
    path.write_text(
        '<export><components><comp ref="U1"><value>Synthetic</value>'
        '<libsource lib="Synthetic" part="Device"/></comp></components>'
        f'<libparts><libpart lib="Synthetic" part="Device"><pins>{pins}</pins>'
        f'</libpart>{parts}</libparts><nets><net name="SIGNAL">'
        '<node ref="U1" pin="1" pinfunction="PG"/></net></nets></export>',
        encoding="utf-8",
    )


@pytest.mark.parametrize("reverse", (False, True))
def test_conflicting_stacked_pin_metadata_is_not_selected(tmp_path: Path, reverse: bool) -> None:
    records = ['<pin num="1" name="PG" type="output"/>', '<pin num="1" name="EN" type="input"/>']
    if reverse:
        records.reverse()
    path = tmp_path / "netlist.xml"
    _write_netlist(path, "".join(records))
    observed = read_netlist(path)
    assert observed.component_pin_numbers["U1"] == ("1",)
    assert "U1.1" not in observed.pin_functions
    assert "U1.1" not in observed.pin_electrical_types


def test_identical_stacked_pin_metadata_is_usable(tmp_path: Path) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, '<pin num="1" name="PG" type="output"/>' * 2)
    observed = read_netlist(path)
    assert observed.pin_functions["U1.1"] == "PG"
    assert observed.pin_electrical_types["U1.1"] == "output"


def test_duplicate_native_library_part_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, "", '<libpart lib="Synthetic" part="Device"><pins/></libpart>')
    with pytest.raises(ValueError, match="Duplicate native library part"):
        read_netlist(path)


def test_case_variant_native_component_references_are_rejected(tmp_path: Path) -> None:
    path = tmp_path / "netlist.xml"
    path.write_text(
        '<export><components><comp ref="U1"><value>Synthetic</value></comp>'
        '<comp ref="u1"><value>Synthetic</value></comp></components></export>',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate reference"):
        read_netlist(path)


@pytest.mark.parametrize("reverse", (False, True))
def test_conflicting_node_fallback_functions_are_not_selected(
    tmp_path: Path, reverse: bool
) -> None:
    nodes = [
        '<node ref="U1" pin="1" pinfunction="PG"/>',
        '<node ref="U1" pin="1" pinfunction="EN"/>',
    ]
    if reverse:
        nodes.reverse()
    path = tmp_path / "netlist.xml"
    path.write_text(
        '<export><components><comp ref="U1"><value>Synthetic</value></comp></components>'
        f'<nets><net name="SIGNAL">{"".join(nodes)}</net></nets></export>',
        encoding="utf-8",
    )
    assert "U1.1" not in read_netlist(path).pin_functions


@pytest.mark.parametrize("nodes", (("PG",), ("EN",), ("PG", "EN"), ("EN", "PG")))
def test_native_node_functions_must_agree_with_library(
    tmp_path: Path, nodes: tuple[str, ...]
) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, '<pin num="1" name="PG" type="output"/>')
    source = path.read_text(encoding="utf-8")
    source = source.replace(
        '<node ref="U1" pin="1" pinfunction="PG"/>',
        "".join(f'<node ref="U1" pin="1" pinfunction="{name}"/>' for name in nodes),
    )
    path.write_text(source, encoding="utf-8")
    functions = read_netlist(path).pin_functions
    assert functions.get("U1.1") == ("PG" if nodes == ("PG",) else None)


@pytest.mark.parametrize(
    ("reference", "error"), (("u1", "differs from U1"), ("U2", "unknown component"))
)
def test_native_nodes_require_exact_component_reference(
    tmp_path: Path, reference: str, error: str
) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, '<pin num="1" name="PG" type="output"/>')
    source = path.read_text(encoding="utf-8").replace('<node ref="U1"', f'<node ref="{reference}"')
    path.write_text(source, encoding="utf-8")
    with pytest.raises(ValueError, match=error):
        read_netlist(path)


@pytest.mark.parametrize(
    ("types", "expected"),
    (
        (("output",), "output"),
        (("output+no_connect",), "output"),
        (("input",), None),
        (("output", "input"), None),
        (("input", "output"), None),
    ),
)
def test_native_node_types_must_agree_with_library(tmp_path: Path, types, expected) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(path, '<pin num="1" name="PG" type="output"/>')
    source = path.read_text(encoding="utf-8").replace(
        '<node ref="U1" pin="1" pinfunction="PG"/>',
        "".join(f'<node ref="U1" pin="1" pinfunction="PG" pintype="{kind}"/>' for kind in types),
    )
    if any(kind.endswith("+no_connect") for kind in types):
        source = source.replace('name="SIGNAL"', 'name="unconnected-(U1-Pad1)"')
    path.write_text(source, encoding="utf-8")
    assert read_netlist(path).pin_electrical_types.get("U1.1") == expected


def test_node_type_cannot_resolve_conflicting_library_types(tmp_path: Path) -> None:
    path = tmp_path / "netlist.xml"
    _write_netlist(
        path, '<pin num="1" name="PG" type="output"/><pin num="1" name="PG" type="input"/>'
    )
    source = path.read_text(encoding="utf-8").replace(
        'pinfunction="PG"', 'pinfunction="PG" pintype="output"'
    )
    path.write_text(source, encoding="utf-8")
    assert "U1.1" not in read_netlist(path).pin_electrical_types
