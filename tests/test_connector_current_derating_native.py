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


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_peak_derating_reference(tmp_path: Path, version: str) -> None:
    from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
    from tests.test_connector_contact_pulse import pulse_limit
    from tests.test_connector_pulse_thermal import thermal_budget

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    output = tmp_path / "peak.xml"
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
    for temperature, expected in ((56, "PASS"), (55, "FAIL")):
        curve = derating().model_copy(
            update={
                "thermal_reference": "contact-peak",
                "maximum_operating_temperature_c": temperature,
            }
        )
        item = contact(expected_function="Pin_1", expected_net="OUTPUT").model_copy(
            update={
                "current_derating": curve,
                "loss_limit": _limit(),
                "pulse_limit": pulse_limit(),
                "pulse_thermal_budget": thermal_budget(),
            }
        )
        spec = requirement(contacts=(item,))
        connector = spec.requirements[0].model_copy(
            update={"expected_part_id": "SYNTHETIC-HEADER-2P-3A"}
        )
        rows = connector_contact_rating_checks(
            spec.model_copy(update={"requirements": (connector,)}), observed
        )
        assert (
            next(
                row for row in rows if row.id.endswith("/current-derating/thermal-reference")
            ).status
            == expected
        ), rows


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_parallel_derated_capacity(tmp_path: Path, version: str) -> None:
    from kicad_tooling.hwrepo.connector_contact_group_ratings import contact_group_checks
    from kicad_tooling.hwrepo.native_pin_evidence import exact_native_pin_assignments
    from tests.test_connector_parallel_current import (
        _requirement,  # pyright: ignore[reportPrivateUsage]
    )

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_text(FIXTURE.read_text().replace('(label "GND"', '(label "OUTPUT"'))
    command = execute_kicad_cli(image, ("kicad-cli", "version"), tmp_path, home_directory="version")
    assert command.returncode == 0 and command.stdout.strip() == version
    output = tmp_path / "parallel.xml"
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
    for allowance, expected in ((2, "PASS"), (0.5, "FAIL")):
        entry = _requirement(1.6)
        curve = derating().model_copy(
            update={
                "points": tuple(
                    point.model_copy(update={"allowable_current_a": allowance})
                    for point in derating().points
                )
            }
        )
        contacts = tuple(
            item.model_copy(
                update={
                    "current_derating": curve,
                    "expected_function": f"Pin_{index}",
                    "expected_net": "OUTPUT",
                }
            )
            for index, item in enumerate(entry.contacts, 1)
        )
        # The synthetic fixture joins both contacts to the same native net.
        assert observed.component_pin_numbers["J1"] == ("1", "2")
        assert observed.pin_functions["J1.1"] == "Pin_1"
        assert observed.pin_functions["J1.2"] == "Pin_2"
        assignments = exact_native_pin_assignments(observed)
        assert assignments[("j1", "1")] == "OUTPUT"
        assert assignments[("j1", "2")] == "OUTPUT"
        rows = contact_group_checks(
            entry.model_copy(update={"contacts": contacts}), {"a", "b"}, "native"
        )
        assert next(row for row in rows if row.id.endswith("/parallel-demand")).status == expected
