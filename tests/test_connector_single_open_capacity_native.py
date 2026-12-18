"""Exercise single-open capacity with native synthetic connector assignments."""

import hashlib
import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_contact_rating_models import ConnectorContactRatingAnalysis
from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_connector_loaded_contacts import population
from tests.test_connector_parallel_current import _requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]
FIXTURES = Path(__file__).parent / "fixtures/design_lint/connector-parallel-contact-native"
HASHES = {
    "control": "11781e7fd4f31301e64adb8c841fae999c9d968631a88792eea9a7a0d99f3953",
    "fault": "907a521a3f75d7392aaa8bb922fb27fa937c46b776b266b54a004abe1d20c2f4",
}


def test_parallel_contact_fixture_hashes():
    assert {
        name: hashlib.sha256((FIXTURES / f"{name}.kicad_sch").read_bytes()).hexdigest()
        for name in HASHES
    } == HASHES


@pytest.mark.native_kicad
@pytest.mark.slow
@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_parallel_capacity_requires_exact_assignments(tmp_path: Path, version: str):
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    entry = _requirement(0.8)
    contacts = tuple(
        contact.model_copy(update={"expected_function": function, "expected_net": "+3V3"})
        for contact, function in zip(entry.contacts, ("BIAS_IN", "2"), strict=True)
    )
    entry = entry.model_copy(
        update={
            "expected_symbol": "Lint:NamedPeerPowerInputA",
            "expected_footprint": "Synthetic:Package",
            "expected_part_id": "SYNTHETIC-CONNECTOR-NAMED-INPUT-001",
            "contacts": contacts,
            "current_groups": (
                entry.current_groups[0].model_copy(update={"require_single_open_capacity": True}),
            ),
        }
    )
    spec = ConnectorContactRatingAnalysis(basis="Synthetic native capacity", requirements=(entry,))
    for name, expected in (("control", "PASS"), ("fault", "NOT_APPLICABLE")):
        source = tmp_path / f"{name}.kicad_sch"
        source.write_bytes((FIXTURES / source.name).read_bytes())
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
                "-o",
                str(output),
                str(source),
            ),
            tmp_path,
            home_directory=name,
        )
        assert command.returncode == 0, command.model_dump_json(indent=2)
        checks = connector_contact_rating_checks(spec, read_netlist(output))
        capacity = next(check for check in checks if check.id.endswith("/single-open-capacity"))
        assert capacity.status == expected
        if name == "control":
            for limit, thermal_status in ((0.8, "PASS"), (0.7, "FAIL")):
                loaded = population(((0, 50, limit),)).model_copy(
                    update={"contact_ids": tuple(c.id for c in entry.contacts)}
                )
                configured = spec.model_copy(
                    update={
                        "requirements": (
                            entry.model_copy(update={"loaded_contact_populations": (loaded,)}),
                        )
                    }
                )
                checks = connector_contact_rating_checks(configured, read_netlist(output))
                assert (
                    next(c for c in checks if c.id.endswith("/loaded-operating/current")).status
                    == thermal_status
                )
