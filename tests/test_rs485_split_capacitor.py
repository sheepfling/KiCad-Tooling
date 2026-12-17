"""Reviewed RS-485 split midpoint capacitor fault and control cases."""

import pytest

from kicad_tooling.hwrepo.rs485_heuristics import rs485_checks
from tests.electrical_rs485_support import rs485_capacitor_requirement, with_rs485_capacitor

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("fault", ("control", "missing", "dnp", "value", "symbol", "net"))
def test_midpoint_capacitor_uses_exact_native_evidence(fault: str) -> None:
    spec = rs485_capacitor_requirement()
    source = with_rs485_capacitor(spec, fault)
    checks = {item.id: item for item in rs485_checks(spec, source)}
    check = checks["rs485/fieldbus/pair/shared/termination/local-end/midpoint-capacitor"]
    assert check.status == ("PASS" if fault == "control" else "FAIL")
