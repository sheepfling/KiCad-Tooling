"""Native connector assignments for the pulse thermal screen."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_connector_contact_loss import _limit  # pyright: ignore[reportPrivateUsage]
from tests.test_connector_contact_pulse import pulse_limit
from tests.test_connector_contact_ratings import contact, requirement
from tests.test_connector_pulse_thermal import thermal_budget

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
def test_native_connector_pulse_temperature(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    version_command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory="version"
    )
    assert version_command.returncode == 0 and version_command.stdout.strip() == version
    output = tmp_path / "pulse.xml"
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
    for maximum, expected in ((56, "PASS"), (55, "FAIL")):
        item = contact(expected_function="Pin_1", expected_net="OUTPUT").model_copy(
            update={
                "loss_limit": _limit(),
                "pulse_limit": pulse_limit(),
                "pulse_thermal_budget": thermal_budget().model_copy(
                    update={"maximum_contact_temperature_c": maximum}
                ),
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
            next(row for row in rows if row.id.endswith("/pulse-thermal/temperature")).status
            == expected
        ), rows


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_connector_periodic_temperature(tmp_path: Path, version: str) -> None:
    from tests.test_connector_periodic_thermal import (
        _contact,  # pyright: ignore[reportPrivateUsage]
    )

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    version_command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory="version"
    )
    assert version_command.returncode == 0 and version_command.stdout.strip() == version
    output = tmp_path / "periodic.xml"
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
    for maximum, expected in ((72, "PASS"), (71, "FAIL")):
        item = _contact().model_copy(
            update={"expected_function": "Pin_1", "expected_net": "OUTPUT"}
        )
        assert item.pulse_thermal_budget is not None
        item = item.model_copy(
            update={
                "pulse_thermal_budget": item.pulse_thermal_budget.model_copy(
                    update={"maximum_contact_temperature_c": maximum}
                )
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
            next(row for row in rows if row.id.endswith("/periodic-thermal/temperature")).status
            == expected
        ), rows


@pytest.mark.skipif(
    os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
    reason="Requires pinned native KiCad images",
)
@pytest.mark.parametrize("version", tuple(PINNED_NATIVE_KICAD_IMAGES))
def test_native_linked_initial_temperature(tmp_path: Path, version: str) -> None:
    from kicad_tooling.hwrepo.connector_contact_thermal import ConnectorContactThermalLimit
    from kicad_tooling.hwrepo.connector_periodic_thermal import ConnectorPeriodicThermalBudget
    from tests.test_connector_contact_repetition import repetition_limit

    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    version_command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory="version"
    )
    assert version_command.returncode == 0 and version_command.stdout.strip() == version
    output = tmp_path / "initial.xml"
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
    thermal = ConnectorContactThermalLimit(
        maximum_ambient_c=50,
        maximum_contact_temperature_c=100,
        thermal_resistance_c_per_w=10,
        basis="Synthetic steady-state model",
    )
    for initial, periodic, expected in (
        (51, False, "PASS"),
        (50.9, False, "FAIL"),
        (58, True, "PASS"),
        (51, True, "FAIL"),
    ):
        item = contact(expected_function="Pin_1", expected_net="OUTPUT").model_copy(
            update={
                "loss_limit": _limit(),
                "pulse_limit": pulse_limit(),
                "repetition_limit": repetition_limit().model_copy(
                    update={"minimum_period_s": 0.02, "allowable_rms_current_a": 4}
                )
                if periodic
                else None,
                "periodic_thermal_budget": ConnectorPeriodicThermalBudget(
                    minimum_valid_period_s=0.02,
                    maximum_valid_duration_s=0.01,
                    maximum_peak_impedance_c_per_w=1,
                    basis="Synthetic periodic impedance",
                )
                if periodic
                else None,
                "thermal_limit": thermal,
                "pulse_thermal_budget": thermal_budget().model_copy(
                    update={
                        "initial_thermal_reference": "steady-state",
                        "maximum_initial_temperature_c": initial,
                        "maximum_contact_temperature_c": 100 if periodic else 67,
                    }
                ),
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
            next(row for row in rows if row.id.endswith("/thermal/initial-temperature")).status
            == expected
        ), rows

    for ceiling, expected in ((56, "PASS"), (55, "FAIL")):
        item = contact(expected_function="Pin_1", expected_net="OUTPUT").model_copy(
            update={
                "loss_limit": _limit(),
                "pulse_limit": pulse_limit(),
                "thermal_limit": ConnectorContactThermalLimit(
                    maximum_ambient_c=40,
                    maximum_contact_temperature_c=ceiling,
                    thermal_resistance_c_per_w=10,
                    basis="Synthetic installed contact ceiling",
                ),
                "pulse_thermal_budget": thermal_budget().model_copy(
                    update={"maximum_contact_temperature_c": 100}
                ),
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
            next(row for row in rows if row.id.endswith("/pulse-thermal/temperature")).status
            == expected
        )

    from tests.test_connector_pulse_loss import pulse_loss_limit

    for resistance, expected in ((0.1, "PASS"), (0.2, "FAIL")):
        item = contact(expected_function="Pin_1", expected_net="OUTPUT").model_copy(
            update={
                "loss_limit": _limit(),
                "pulse_limit": pulse_limit(),
                "pulse_loss_limit": pulse_loss_limit().model_copy(
                    update={"maximum_resistance_ohms": resistance}
                ),
                "pulse_thermal_budget": thermal_budget().model_copy(
                    update={"maximum_contact_temperature_c": 70}
                ),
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
            next(row for row in rows if row.id.endswith("/pulse-thermal/temperature")).status
            == expected
        )
