"""Native no-connect markers cannot satisfy a reviewed connector power contact."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview, InterfacePin, InterfaceRecord
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="Uses pinned synthetic schematic exports",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize("case", ("no-connect-fault", "control"))
def test_native_power_no_connect(tmp_path: Path, version: str, case: str) -> None:
    source = (
        Path(__file__).parent
        / "fixtures/design_lint/generic-component-power-input"
        / f"{case}.kicad_sch"
    )
    hashes = {
        "no-connect-fault": "664e619ceaba71c27bd7acfaa0bb4563ab3203b33a03c564b2a8f7c6bdf4c4bd",
        "control": "67d6ad249e1caa2095b3a408457e6a1710fb9bb6ef7d8e5cb1fdcdd7710b43ec",
    }
    assert hashlib.sha256(source.read_bytes()).hexdigest() == hashes[case]
    local = tmp_path / "source.kicad_sch"
    local.write_bytes(source.read_bytes())
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    native = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert native.returncode == 0 and native.stdout.strip() == version
    output = tmp_path / "netlist.xml"
    command = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "-o",
            str(output),
            str(local),
        ),
        tmp_path,
        home_directory="export",
    )
    assert command.returncode == 0, command.stderr
    observed = read_netlist(output)
    interface = InterfaceRecord(
        id="synthetic",
        revision="1",
        pins=tuple(
            InterfacePin(
                number=n,
                signal=f"contact-{n}",
                role="supply" if n == "1" else "other",
                direction="passive",
                voltage_domain="rail",
                mating="synthetic",
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for n in ("1", "2")
        ),
    )
    review = ConnectorInterfaceReview(
        reference="U1",
        disposition="interface",
        basis="Synthetic power contact",
        interface_id="synthetic",
        pin_map={"1": "1", "2": "2"},
        require_connected_power_roles=True,
    )
    report = evaluate(observed, ("synthetic",), (review,), {"synthetic": interface})
    entry = next(item for item in report.entries if item.reference == "U1")
    assert (entry.status == "COVERED") == (case == "control")
