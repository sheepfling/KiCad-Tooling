"""Check explicit PCB return mappings against exact-version native exports."""

import hashlib
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_return_schematic_checks import pcb_return_schematic_checks
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_connector_return_domains_native_fixture_lane import EXPECTED_SOURCE_HASHES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="Uses the pinned synthetic connector schematic lane",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize("case", ("fault", "control"))
def test_native_return_mapping(tmp_path: Path, version: str, case: str) -> None:
    source = (
        Path(__file__).parent
        / "fixtures/design_lint/connector-return-domains-native"
        / f"cross-interface-{case}.kicad_sch"
    )
    assert hashlib.sha256(source.read_bytes()).hexdigest() == EXPECTED_SOURCE_HASHES[case]
    local = tmp_path / source.name
    shutil.copyfile(source, local)
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    version_command = execute_kicad_cli(
        image,
        ("kicad-cli", "version"),
        tmp_path,
        home_directory=f"return-mapping-version-{version}",
    )
    assert version_command.returncode == 0
    assert version_command.stdout.strip() == version
    command = execute_kicad_cli(
        image,
        (
            "kicad-cli",
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "--output",
            str(tmp_path / "netlist.xml"),
            str(local),
        ),
        tmp_path,
        home_directory=f"return-mapping-{version}-{case}",
    )
    assert command.returncode == 0, command.model_dump_json(indent=2)
    observed = read_netlist(tmp_path / "netlist.xml")
    expected_net = next(net for net, pins in observed.nets.items() if "J1.7" in pins)
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic return mapping",
        domains=(
            PcbReturnDomainRequirement(
                id="return",
                basis="Synthetic reviewed common return",
                topology="direct",
                endpoints=tuple(
                    PcbReturnEndpointRequirement(
                        pad=f"J{n}.7",
                        schematic_pin=f"J{n}.7",
                        net=expected_net,
                        footprint="Synthetic:USB" if n == 1 else "Synthetic:UART",
                    )
                    for n in (1, 2)
                ),
            ),
        ),
    )
    checks = pcb_return_schematic_checks(spec, observed)
    by_id = {check.id: check.status for check in checks}
    assert by_id["pcb-return-paths/return/schematic-footprint/J1.7"] == "PASS"
    assert by_id["pcb-return-paths/return/schematic-footprint/J2.7"] == "PASS"
    assert by_id["pcb-return-paths/return/schematic/J1.7"] == "PASS"
    assert by_id["pcb-return-paths/return/schematic/J2.7"] == (
        "FAIL" if case == "fault" else "PASS"
    )
