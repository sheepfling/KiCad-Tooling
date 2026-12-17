"""Reviewed RS-485 split midpoint capacitor fault and control cases."""

import pytest

from kicad_tooling.hwrepo.rs485_heuristics import rs485_checks
from kicad_tooling.hwrepo.split_termination_capacitor_models import (
    SplitTerminationCapacitorRequirement,
)
from tests.electrical_rs485_support import rs485_capacitor_requirement, with_rs485_capacitor

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


@pytest.mark.parametrize("fault", ("control", "missing", "dnp", "value", "symbol", "net"))
def test_midpoint_capacitor_uses_exact_native_evidence(fault: str) -> None:
    spec = rs485_capacitor_requirement()
    source = with_rs485_capacitor(spec, fault)
    checks = {item.id: item for item in rs485_checks(spec, source)}
    check = checks["rs485/fieldbus/pair/shared/termination/local-end/midpoint-capacitor"]
    assert check.status == ("PASS" if fault == "control" else "FAIL")


@pytest.mark.parametrize("pin", ("C90", "C90.EXTRA.1", "C91.1", "C90.2"))
def test_capacitor_rejects_invalid_or_duplicate_pin_owners(pin: str) -> None:
    cap = rs485_capacitor_requirement().buses[0].pairs[0].terminations[0].midpoint_capacitor
    assert cap is not None
    values = cap.model_dump()
    values["midpoint_pin"] = pin
    with pytest.raises(ValueError):
        SplitTerminationCapacitorRequirement.model_validate(values)


def test_explicitly_open_capacitor_pin_cannot_pass_on_contradictory_evidence() -> None:
    spec = rs485_capacitor_requirement()
    source = with_rs485_capacitor(spec).model_copy(
        update={"unconnected_nets": {"OPEN": ("C90.2",)}}
    )
    checks = {item.id: item for item in rs485_checks(spec, source)}
    check = checks["rs485/fieldbus/pair/shared/termination/local-end/midpoint-capacitor"]
    assert check.status == "FAIL"
    assert "explicitly reported unconnected" in check.detail


def test_capacitor_reference_cannot_be_a_pair_line() -> None:
    values = rs485_capacitor_requirement().model_dump()
    pair = values["buses"][0]["pairs"][0]
    pair["terminations"][0]["midpoint_capacitor"]["reference_net"] = pair["line_1_net"]
    from kicad_tooling.hwrepo.rs485_models import Rs485Analysis

    with pytest.raises(ValueError, match="reference must differ from pair nets"):
        Rs485Analysis.model_validate(values)
