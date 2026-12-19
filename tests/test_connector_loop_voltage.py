"""Reviewed connector loop voltage budget includes both contact drops."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from kicad_tooling.hwrepo.connector_loop_loss import ConnectorLoopVoltageBudget
from tests.test_connector_contact_ratings import netlist
from tests.test_connector_loop_loss import _analysis  # pyright: ignore[reportPrivateUsage]

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("minimum", "fault", "expected"),
    ((4.8, None, "PASS"), (4.81, None, "FAIL"), (4.8, "wrong-net", "NOT_APPLICABLE")),
)
def test_load_voltage_budget(minimum: float, fault: str | None, expected: str) -> None:
    analysis = _analysis()
    connector = analysis.requirements[0]
    budget = ConnectorLoopVoltageBudget(
        minimum_source_voltage_v=5.0,
        minimum_load_voltage_v=minimum,
        basis="Synthetic minimum source and load terminal requirements",
    )
    loop = connector.loop_loss_limits[0].model_copy(update={"voltage_budget": budget})
    connector = connector.model_copy(update={"loop_loss_limits": (loop,)})
    analysis = analysis.model_copy(update={"requirements": (connector,)})
    checks = connector_contact_rating_checks(analysis, netlist(fault=fault))
    check = next(row for row in checks if row.id.endswith("/loop/supply/return/load-voltage"))
    assert check.status == expected
    if fault is None:
        assert check.observed == 4.8


def test_external_loop_resistance_affects_only_terminal_voltage() -> None:
    analysis = _analysis()
    connector = analysis.requirements[0]
    budget = ConnectorLoopVoltageBudget(
        minimum_source_voltage_v=5.0,
        minimum_load_voltage_v=4.7,
        basis="Synthetic terminal budget",
        maximum_external_loop_resistance_ohm=0.2,
        external_resistance_basis="Synthetic cable and trace maximum resistance",
    )
    loop = connector.loop_loss_limits[0].model_copy(update={"voltage_budget": budget})
    connector = connector.model_copy(update={"loop_loss_limits": (loop,)})
    analysis = analysis.model_copy(update={"requirements": (connector,)})
    rows = connector_contact_rating_checks(analysis, netlist())
    assert next(row for row in rows if row.id.endswith("/loop/supply/return/drop")).status == "PASS"
    voltage = next(row for row in rows if row.id.endswith("/loop/supply/return/load-voltage"))
    assert voltage.status == "FAIL"
    assert voltage.observed == 4.6


def test_external_loop_resistance_requires_basis() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="reviewed bound and basis"):
        ConnectorLoopVoltageBudget(
            minimum_source_voltage_v=5.0,
            minimum_load_voltage_v=4.7,
            basis="Synthetic terminal budget",
            maximum_external_loop_resistance_ohm=0.2,
        )
