"""Fuse coordination requires the exact native terminal number."""

import pytest

from kicad_tooling.hwrepo.connector_fuse_withstand import connector_fuse_withstand_check
from tests.test_connector_fuse_withstand import fuse_requirements, withstand
from tests.test_fuse_interrupting import fuse_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("number", "expected"), (("A", "PASS"), ("a", "FAIL")))
def test_fuse_terminal_number_case(number: str, expected: str) -> None:
    observed = fuse_netlist()
    observed = observed.model_copy(
        update={
            "component_pin_numbers": {"F1": ("1", "A")},
            "nets": {
                net: tuple("F1.A" if pin == "F1.2" else pin for pin in pins)
                for net, pins in observed.nets.items()
            },
        }
    )
    spec = fuse_requirements()
    fuse = spec.requirements[0]
    fuse = fuse.model_copy(update={"pins": ("F1.1", "F1.A")})
    spec = spec.model_copy(update={"requirements": (fuse,)})
    limit = withstand().model_copy(update={"fuse_terminal_pin": f"F1.{number}"})
    result = connector_fuse_withstand_check(
        limit, "FUSED", spec, observed, "withstand", applicable=True
    )
    assert result.status == expected, result


def test_fuse_terminal_reference_is_case_insensitive() -> None:
    result = connector_fuse_withstand_check(
        withstand().model_copy(update={"fuse_terminal_pin": "f1.2"}),
        "FUSED",
        fuse_requirements(),
        fuse_netlist(),
        "withstand",
        applicable=True,
    )
    assert result.status == "PASS"


@pytest.mark.parametrize("pin", ("F1", "F1.2.3"))
def test_fuse_terminal_requires_one_pin_number(pin: str) -> None:
    from pydantic import ValidationError

    limit = withstand()
    with pytest.raises(ValidationError, match="exact reference and pin number"):
        type(limit).model_validate({**limit.model_dump(), "fuse_terminal_pin": pin})
