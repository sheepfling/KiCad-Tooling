"""Digest-pinned native coverage for mixed USB multi-pin topologies."""

from __future__ import annotations

import hashlib
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.design_lint_fixtures import coach
from tests.native_kicad_support import execute_kicad_cli

RULE_ID = "bus.usb_unmapped_multi_pin_topology"
IMAGES = {
    "10.0.0": "ghcr.io/kicad/kicad:10.0.0@sha256:"
    "9549d3a08e0822f9434a9eda0782c812451ab4a733c73535f9e8beed42039bc3",
    "10.0.5": "ghcr.io/kicad/kicad:10.0.5@sha256:"
    "fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c",
}
FIXTURE_ROOT = Path(__file__).parent / "fixtures/design_lint"
FAULT = FIXTURE_ROOT / "usb-mixed-multi-pin-topology-native/fault.kicad_sch"
CONTROL = FIXTURE_ROOT / "usb-data-path-native/integrated-phy-direct.kicad_sch"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_USB_DATA_PATH_FIXTURES") != "1",
        reason="native USB path fixtures run in the digest-pinned package acceptance lane",
    ),
]


def _export_netlist(tmp_path: Path, fixture: Path, version: str, repeat: int):
    output = tmp_path / version / "native-output"
    output.mkdir(parents=True, exist_ok=True)
    netlist_path = output / f"{fixture.parent.name}-{fixture.stem}-{repeat}.xml"
    result = execute_kicad_cli(
        IMAGES[version],
        (
            "kicad-cli",
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "--output",
            str(netlist_path),
            str(fixture),
        ),
        tmp_path,
        home_directory=f"usb-mixed-{version}-{fixture.stem}-{repeat}",
        fixture_directory=FIXTURE_ROOT,
        output_directory=output,
    )
    assert result.error is None, result.model_dump_json(indent=2)
    assert result.returncode == 0, result.model_dump_json(indent=2)
    xml = ET.parse(netlist_path).getroot()
    assert xml.findtext("./design/tool") == f"Eeschema {version}"
    return read_netlist(netlist_path)


def _evaluate_source_bound(netlist):
    netlist_sha256 = hashlib.sha256(netlist.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        "synthetic-usb-mixed-topology",
        coach(netlist, netlist_sha256),
        DesignLintPolicy(),
    )
    assert report.netlist_sha256 == netlist_sha256
    return report


@pytest.mark.parametrize("version", tuple(IMAGES))
@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_native_mixed_usb_fault_and_direct_control_are_repeatable(
    tmp_path: Path,
    version: str,
) -> None:
    assert digest(FAULT) == "1e4045153eb31450c0721e8531d739e6a777fe0d5f772e86e603eb1d41440a8a"
    assert digest(CONTROL) == "e93371b78de2ba8c473ccde0579e551d0da0b44b5d9ed417473ab1dd63781d27"

    fault = _export_netlist(tmp_path, FAULT, version, 1)
    fault_repeat = _export_netlist(tmp_path, FAULT, version, 2)
    control = _export_netlist(tmp_path, CONTROL, version, 1)
    control_repeat = _export_netlist(tmp_path, CONTROL, version, 2)

    assert fault == fault_repeat
    assert control == control_repeat
    assert {"J1.1", "U1.1", "U2.1", "U2.2"} <= set(fault.nets["USB_DP_SHARED"])
    assert {"J1.2", "U2.3"} <= set(fault.nets["USB_DM_PORT"])
    assert {"U1.2", "U2.4"} <= set(fault.nets["USB_DM_PHY"])
    fault_report = _evaluate_source_bound(fault)
    fault_findings = tuple(item for item in fault_report.findings if item.rule_id == RULE_ID)
    assert len(fault_findings) == 1
    assert fault_findings[0].evidence["USB_topology_kind"] == ("mixed_endpoint_nets",)

    assert {"J1.1", "U1.1"} <= set(control.nets["USB_D+"])
    assert {"J1.2", "U1.2"} <= set(control.nets["USB_D-"])
    assert "U2" not in control.components
    assert not any(item.rule_id == RULE_ID for item in _evaluate_source_bound(control).findings)
