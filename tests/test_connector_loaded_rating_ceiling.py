"""Thermal table allowances cannot exceed source-rated contact current."""

import pytest

from kicad_tooling.hwrepo.connector_contact_ratings import connector_contact_rating_checks
from tests.test_connector_contact_ratings import netlist
from tests.test_connector_loaded_contacts import configured, population

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("allowance", "expected"), ((3, "PASS"), (3.01, "FAIL")))
def test_thermal_allowance_source_ceiling(allowance: float, expected: str) -> None:
    spec = configured(population(((0, 50, allowance),)))
    checks = connector_contact_rating_checks(spec, netlist())
    assert next(c for c in checks if c.id.endswith("/rating-ceiling")).status == expected
    assert next(c for c in checks if c.id.endswith("/loaded-operating/current")).status == "PASS"
    missing = connector_contact_rating_checks(spec, netlist(fault="dnp"))
    assert next(c for c in missing if c.id.endswith("/rating-ceiling")).status == "NOT_APPLICABLE"
