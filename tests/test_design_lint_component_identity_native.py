"""Verify component revision evidence against pinned native KiCad exports."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_component_identity import (
    capture_component_identities,
    compare_component_identities,
)
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_connector_return_domains_native_fixture_lane import (
    EXPECTED_SOURCE_HASHES,
    FIXTURE_ROOT,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="Requires pinned native KiCad Docker images",
    ),
]


@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_component_identity_revision(tmp_path: Path, version: str) -> None:
    source = (FIXTURE_ROOT / "cross-interface-control.kicad_sch").read_bytes()
    assert hashlib.sha256(source).hexdigest() == EXPECTED_SOURCE_HASHES["control"]
    revised = source.replace(b"Synthetic USB interface", b"Revised USB interface").replace(
        b"(dnp no)", b"(dnp yes)", 1
    )
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory=f"identity-version-{version}"
    )
    assert command.returncode == 0 and command.stdout.strip() == version
    observations = []
    for name, content in (("baseline", source), ("revised", revised)):
        schematic = tmp_path / f"{name}.kicad_sch"
        schematic.write_bytes(content)
        output = tmp_path / f"{name}.xml"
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
                str(output),
                str(schematic),
            ),
            tmp_path,
            home_directory=f"identity-{version}-{name}",
        )
        assert command.returncode == 0, command.model_dump_json(indent=2)
        observations.append(read_netlist(output))
    assert observations[0].nets == observations[1].nets
    changes = compare_component_identities(
        *(capture_component_identities(item) for item in observations)
    )
    assert [(item.reference, item.fields_changed) for item in changes] == [("J1", ("value", "dnp"))]
