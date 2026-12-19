"""Native export controls for a reviewed two-contact loop."""

import os
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.connector_contact_loss import ConnectorContactLossLimit
from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_loop_loss import (
    ConnectorLoopLossLimit,
    ConnectorLoopVoltageBudget,
    ConnectorTotalLoopPowerBudget,
)
from kicad_tooling.hwrepo.native_report_parsing import read_netlist
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES
from tests.test_connector_contact_ratings import contact, requirement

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
def test_native_connector_loop_loss(tmp_path: Path, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    source = tmp_path / FIXTURE.name
    source.write_bytes(FIXTURE.read_bytes())
    version_command = execute_kicad_cli(
        image, ("kicad-cli", "version"), tmp_path, home_directory="version"
    )
    assert version_command.returncode == 0 and version_command.stdout.strip() == version
    output = tmp_path / "loop.xml"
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
    loss = ConnectorContactLossLimit(
        maximum_resistance_ohms=0.1,
        maximum_drop_v=1.0,
        maximum_power_w=1.0,
        basis="Synthetic contact resistance",
    )
    contacts = (
        contact(id="supply", expected_function="Pin_1", expected_net="OUTPUT").model_copy(
            update={"loss_limit": loss}
        ),
        contact(
            id="return", pin_number="2", expected_function="Pin_2", expected_net="GND"
        ).model_copy(update={"loss_limit": loss}),
    )
    analysis = requirement(contacts=contacts)
    connector = analysis.requirements[0].model_copy(
        update={"expected_part_id": "SYNTHETIC-HEADER-2P-3A"}
    )
    for limit, status in ((0.2, "PASS"), (0.19, "FAIL")):
        loop = ConnectorLoopLossLimit(
            supply_contact_id="supply",
            return_contact_id="return",
            maximum_loop_current_a=1.0,
            maximum_loop_drop_v=limit,
            maximum_loop_power_w=0.2,
            basis="Synthetic loop",
            total_power_budget=ConnectorTotalLoopPowerBudget(
                maximum_total_power_w=0.4 if status == "PASS" else 0.39,
                maximum_external_resistance_ohm=0.2,
                basis="Synthetic total-loop power budget",
            ),
            voltage_budget=ConnectorLoopVoltageBudget(
                minimum_source_voltage_v=5.0,
                minimum_load_voltage_v=4.8 if status == "PASS" else 4.81,
                basis="Synthetic source and load voltage limits",
            ),
        )
        spec = analysis.model_copy(
            update={"requirements": (connector.model_copy(update={"loop_loss_limits": (loop,)}),)}
        )
        rows = connector_contact_rating_checks(spec, observed)
        assert (
            next(row for row in rows if row.id.endswith("/loop/supply/return/drop")).status
            == status
        ), rows
        assert (
            next(row for row in rows if row.id.endswith("/loop/supply/return/load-voltage")).status
            == status
        ), rows
        assert (
            next(row for row in rows if row.id.endswith("/loop/supply/return/total-power")).status
            == status
        ), rows
