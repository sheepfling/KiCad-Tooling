"""Parallel direct bridges around a mapped fuse."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen
from tests.test_fuse_bypass import bypass_netlist
from tests.test_fuse_interrupting import fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("enabled", "dnp", "value", "expected"),
    [
        (False, (), "0.8", "PASS"),
        (True, (), "0.8", "FAIL"),
        (True, ("R2",), "0.8", "PASS"),
        (True, (), "unknown", "NOT_RUN"),
    ],
)
def test_fuse_parallel_direct(
    enabled: bool, dnp: tuple[str, ...], value: str, expected: str
) -> None:
    observed = bypass_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"value": "0.8"}),
                "R2": observed.components["R2"].model_copy(update={"value": value}),
            },
            "nets": {"VIN": ("F1.1", "R1.1", "R2.1"), "FUSED": ("F1.2", "R1.2", "R2.2")},
            "dnp_components": dnp,
        }
    )
    screen = FuseBypassScreen(
        maximum_resistance_ohm=0.5, basis="Synthetic", include_parallel_direct=enabled
    )
    rating = fuse_rating().model_copy(update={"bypass": screen})
    checks = component_power_rating_checks(fuse_spec(rating), observed)
    assert (
        next(item for item in checks if item.id.endswith("/fuse-resistive-bypass")).status
        == expected
    )


def test_parallel_fuse_requires_direct_scope() -> None:
    with pytest.raises(ValidationError, match="maximum_parts=1"):
        FuseBypassScreen(
            maximum_parts=2,
            maximum_resistance_ohm=0.5,
            basis="Synthetic",
            include_parallel_direct=True,
        )
    screen = FuseBypassScreen(maximum_resistance_ohm=0.5, basis="Synthetic")
    assert "include_parallel_direct" not in screen.model_dump()


def test_upstream_parallel_fuse_bypass() -> None:
    from tests.test_fuse_selectivity import selectivity
    from tests.test_fuse_upstream_bypass import upstream_bypass_netlist

    observed = upstream_bypass_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"value": "0.8"}),
                "R2": observed.components["R1"].model_copy(update={"value": "0.8"}),
            },
            "component_symbols": {**observed.component_symbols, "R2": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R2": ("1", "2")},
            "nets": {
                **observed.nets,
                "SOURCE": ("F2.1", "R1.1", "R2.1"),
                "VIN": ("F2.2", "F1.1", "R1.2", "R2.2"),
            },
        }
    )
    rating = fuse_rating().model_copy(
        update={
            "selectivity": selectivity(),
            "bypass": FuseBypassScreen(
                maximum_resistance_ohm=0.5, basis="Synthetic", include_parallel_direct=True
            ),
        }
    )
    checks = component_power_rating_checks(fuse_spec(rating), observed)
    assert (
        next(item for item in checks if item.id.endswith("/upstream-fuse-resistive-bypass")).status
        == "FAIL"
    )
