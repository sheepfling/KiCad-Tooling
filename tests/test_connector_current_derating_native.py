"""Native connector assignments for reviewed current derating."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_connector_contact_ratings import contact, requirement
from tests.test_connector_current_derating import derating

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
]

FIXTURE = (
    Path(__file__).parent
    / "fixtures/design_lint/component-voltage-ratings/connector-fuse-control.kicad_sch"
)


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_current_derating(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    output = tmp_path / "derating.xml"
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
            str(source),
        ),
        tmp_path,
        home_directory="export",
    )
    assert command.returncode == 0, command.model_dump_json(indent=2)
    observed = read_netlist(output)
    for current, expected in ((1.2, "PASS"), (1.21, "FAIL")):
        item = contact(
            expected_function="Pin_1", expected_net="OUTPUT", maximum_expected_current_a=current
        ).model_copy(update={"current_derating": derating()})
        spec = requirement(contacts=(item,))
        connector = spec.requirements[0].model_copy(
            update={"expected_part_id": "SYNTHETIC-HEADER-2P-3A"}
        )
        rows = connector_contact_rating_checks(
            spec.model_copy(update={"requirements": (connector,)}), observed
        )
        assert (
            next(row for row in rows if row.id.endswith("/current-derating/current")).status
            == expected
        ), rows
