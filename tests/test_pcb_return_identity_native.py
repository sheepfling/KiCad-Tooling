"""Native synthetic export preserves reviewed return part and pin metadata."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from kicad_tooling.hwrepo.pcb_return_identity_models import PcbReturnSchematicIdentity
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnBondRequirement,
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
    PcbReturnPathsAnalysis,
)
from kicad_tooling.hwrepo.pcb_return_schematic_checks import pcb_return_schematic_checks
from kicad_tooling.hwrepo.pcb_return_schematic_identity import (
    return_bond_schematic_identity_check,
)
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
        reason="Pinned native fixture lane",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
@pytest.mark.parametrize("part", ("PORT-A", "PORT-B"))
def test_native_return_identity(tmp_path: Path, version: str, part: str) -> None:
    source = (
        Path(__file__).parent
        / "fixtures/design_lint/connector-return-domains-native/cross-interface-control.kicad_sch"
    )
    assert hashlib.sha256(source.read_bytes()).hexdigest() == EXPECTED_SOURCE_HASHES["control"]
    content = source.read_text()
    for reference, part_id in (("J1", "PORT-A"), ("J2", part)):
        anchor = f'(property "Reference" "{reference}"'
        assert content.count(anchor) == 1
        content = content.replace(
            anchor,
            f'(property "PART_ID" "{part_id}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))\n    '
            + anchor,
        )
    local = tmp_path / "synthetic.kicad_sch"
    local.write_text(content)
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    native_version = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"identity-version-{version}"
    )
    assert native_version.returncode == 0 and native_version.stdout.strip() == version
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
        home_directory=f"identity-{version}-{part}",
    )
    assert command.returncode == 0, command.model_dump_json(indent=2)
    observed = read_netlist(tmp_path / "netlist.xml")
    net = next(name for name, pins in observed.nets.items() if "J1.7" in pins)
    spec = PcbReturnPathsAnalysis(
        basis="Synthetic",
        domains=(
            PcbReturnDomainRequirement(
                id="return",
                basis="Synthetic",
                topology="direct",
                endpoints=tuple(
                    PcbReturnEndpointRequirement(
                        pad=f"J{n}.7",
                        schematic_pin=f"J{n}.7",
                        net=net,
                        footprint="Synthetic:USB" if n == 1 else "Synthetic:UART",
                        schematic_identity=PcbReturnSchematicIdentity(
                            symbol="Lint:PortA",
                            part_id="PORT-A",
                            basis="Synthetic",
                            pin_function="GND",
                            pin_electrical_type="passive",
                        ),
                    )
                    for n in (1, 2)
                ),
            ),
        ),
    )
    checks = {c.id: c.status for c in pcb_return_schematic_checks(spec, observed)}
    assert checks["pcb-return-paths/return/schematic-identity/J1.7"] == "PASS"
    assert checks["pcb-return-paths/return/schematic-identity/J2.7"] == (
        "PASS" if part == "PORT-A" else "FAIL"
    )
    bond = PcbReturnBondRequirement(
        reference="J2",
        footprint="Synthetic:UART",
        pad_groups=(("J2.7", "J2.9"),),
        schematic_nets={"J2.7": "RETURN", "J2.9": "OTHER"},
        schematic_identity=PcbReturnSchematicIdentity(
            symbol="Lint:PortA", part_id="PORT-A", basis="Synthetic"
        ),
    )
    bond_check = return_bond_schematic_identity_check(bond, observed, "return")
    assert bond_check is not None
    assert bond_check.status == ("PASS" if part == "PORT-A" else "FAIL")
