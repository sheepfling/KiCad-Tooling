"""Native synthetic connector and fuse coordination uses exact exported pins."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_connector_contact_ratings import contact, requirement
from tests.test_connector_fuse_withstand import timed_fuse_requirements, withstand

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
def test_native_connector_fuse_coordination(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    output = tmp_path / "fuse-contact.xml"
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
    fuse = timed_fuse_requirements()
    entry = fuse.requirements[0].model_copy(
        update={
            "expected_footprint": "Synthetic:Fuse_1206",
            "expected_part_id": "FUSE-SYNTHETIC",
            "nets": ("INPUT", "OUTPUT"),
        }
    )
    fuse = fuse.model_copy(update={"requirements": (entry,)})
    for bound, expected in ((20, "PASS"), (19, "FAIL")):
        item = contact(expected_function="Pin_1", expected_net="OUTPUT").model_copy(
            update={
                "fuse_withstand": withstand().model_copy(
                    update={"minimum_contact_withstand_a2s": bound}
                )
            }
        )
        spec = requirement(contacts=(item,))
        entry = spec.requirements[0].model_copy(
            update={"expected_part_id": "SYNTHETIC-HEADER-2P-3A"}
        )
        checks = connector_contact_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), observed, fuse
        )
        assert next(c for c in checks if c.id.endswith("/fuse-withstand")).status == expected, (
            checks
        )

    for duration, expected in ((0.1, "PASS"), (0.099, "FAIL")):
        item = contact(expected_function="Pin_1", expected_net="OUTPUT").model_copy(
            update={
                "fuse_withstand": withstand().model_copy(
                    update={
                        "maximum_contact_fault_duration_s": duration,
                        "duration_basis": "Synthetic time limit",
                    }
                )
            }
        )
        spec = requirement(contacts=(item,))
        entry = spec.requirements[0].model_copy(
            update={"expected_part_id": "SYNTHETIC-HEADER-2P-3A"}
        )
        checks = connector_contact_rating_checks(
            spec.model_copy(update={"requirements": (entry,)}), observed, fuse
        )
        assert next(c for c in checks if c.id.endswith("/fuse-duration")).status == expected, checks
