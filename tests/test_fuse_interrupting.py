"""Synthetic fuse interrupting rating scope and fault-current boundaries."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_rating_models import ComponentPowerRatingAnalysis
from kicad_tooling.hwrepo.fuse_interrupting_models import FuseInterruptingRating
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from tests.test_component_power_ratings import requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def fuse_rating():
    return FuseInterruptingRating(
        circuit_kind="DC",
        rated_circuit_kind="DC",
        maximum_circuit_voltage_v=24,
        rated_interrupting_voltage_v=32,
        prospective_fault_current_a=500,
        rated_interrupting_current_a=500,
        fault_basis="Synthetic source fault calculation",
        rating_basis="Synthetic fuse breaking capacity table",
        conditions_basis="Synthetic DC circuit conditions",
    )


def fuse_spec(rating: FuseInterruptingRating) -> ComponentPowerRatingAnalysis:
    spec = requirement()
    entry = spec.requirements[0].model_copy(
        update={
            "id": "input-fuse",
            "reference": "F1",
            "expected_symbol": "Device:Fuse",
            "expected_footprint": "Fuse:Test",
            "expected_part_id": "FUSE-32V",
            "pins": ("F1.1", "F1.2"),
            "nets": ("VIN", "FUSED"),
            "fuse_interrupting": rating,
        }
    )
    return spec.model_copy(update={"requirements": (entry,)})


def fuse_netlist():
    return NetlistContract(
        components={
            "F1": ComponentContract(value="Fuse", footprint="Fuse:Test", part_id="FUSE-32V")
        },
        nets={"VIN": ("F1.1",), "FUSED": ("F1.2",)},
        component_symbols={"F1": "Device:Fuse"},
        component_pin_numbers={"F1": ("1", "2")},
    )


@pytest.mark.parametrize(
    ("change", "scope", "current"),
    [
        ({}, "PASS", "PASS"),
        ({"prospective_fault_current_a": 501}, "PASS", "FAIL"),
        ({"maximum_circuit_voltage_v": 33}, "FAIL", "NOT_APPLICABLE"),
        ({"circuit_kind": "AC"}, "FAIL", "NOT_APPLICABLE"),
    ],
)
def test_fuse_interrupting_limits(change, scope, current):
    checks = component_power_rating_checks(
        fuse_spec(fuse_rating().model_copy(update=change)), fuse_netlist()
    )
    assert next(c for c in checks if c.id.endswith("/fuse-circuit-scope")).status == scope
    assert next(c for c in checks if c.id.endswith("/fuse-interrupting-current")).status == current


def test_fuse_missing_identity_suppresses_rating():
    checks = component_power_rating_checks(
        fuse_spec(fuse_rating()), fuse_netlist().model_copy(update={"dnp_components": ("F1",)})
    )
    assert all(c.status == "NOT_APPLICABLE" for c in checks if "/fuse-" in c.id)


def test_fuse_rating_requires_fuse_symbol():
    spec = requirement()
    with pytest.raises(ValidationError):
        type(spec.requirements[0]).model_validate(
            {
                **spec.requirements[0].model_dump(),
                "fuse_interrupting": fuse_rating().model_dump(),
            }
        )
