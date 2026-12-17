"""Reviewed uniform tolerance bounds for parallel bypass screens."""

from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_resistive_bypass import capacitor_resistive_bypass_check
from kicad_tooling.hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
from kicad_tooling.hwrepo.fuse_bypass import parallel_fuse_chain_check
from kicad_tooling.hwrepo.fuse_bypass_models import FuseBypassScreen
from kicad_tooling.hwrepo.power_path_models import PowerPathMap, power_path_map_sha256
from kicad_tooling.hwrepo.resistor_tolerance import minimum_network_resistance
from tests.test_resistor_parallel_chains import branch_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("model", (CapacitorResistiveBypass, FuseBypassScreen))
def test_tolerance_requires_basis_and_parallel_scope(model) -> None:
    with pytest.raises(ValidationError, match="fraction and basis"):
        model(maximum_resistance_ohm=1, basis="Synthetic", parallel_tolerance_fraction=0.1)
    with pytest.raises(ValidationError, match="parallel screen"):
        model(
            maximum_resistance_ohm=1,
            basis="Synthetic",
            parallel_tolerance_fraction=0.1,
            parallel_tolerance_basis="Synthetic",
        )
    with pytest.raises(ValidationError):
        model(
            maximum_resistance_ohm=1,
            basis="Synthetic",
            include_parallel_direct=True,
            parallel_tolerance_fraction=1,
            parallel_tolerance_basis="Synthetic",
        )


def test_uniform_tolerance_crosses_threshold_for_both_screens() -> None:
    args = {
        "maximum_parts": 2,
        "maximum_resistance_ohm": 0.75,
        "basis": "Synthetic",
        "include_parallel_chains": True,
        "parallel_tolerance_fraction": 0.1,
        "parallel_tolerance_basis": "Synthetic tolerance",
    }
    observed = branch_netlist()
    cap = capacitor_resistive_bypass_check(
        observed, "cap", "bypass", ("A", "B"), CapacitorResistiveBypass(**args), frozenset(), True
    )
    fuse = parallel_fuse_chain_check(
        observed, ("A", "B"), FuseBypassScreen(**args), frozenset(), "fuse"
    )
    assert cap.status == fuse.status == "FAIL"
    assert "0.72 ohm" in cap.detail
    assert minimum_network_resistance(Fraction(4, 5), 0.1) == Fraction(18, 25)


def test_power_path_tolerance_changes_digest() -> None:
    from tests.test_power_path_resistive_bypass import resistive_map

    original = resistive_map()
    raw = original.model_dump()
    raw["paths"][0].update(
        low_resistance_bypass_parallel_direct=True,
        low_resistance_bypass_tolerance_fraction=0.1,
        low_resistance_bypass_tolerance_basis="Synthetic",
    )
    updated = PowerPathMap.model_validate(raw)
    assert power_path_map_sha256(original) != power_path_map_sha256(updated)
    assert "low_resistance_bypass_tolerance_fraction" not in original.model_dump()["paths"][0]


def test_power_path_direct_tolerance_crosses_threshold() -> None:
    from kicad_tooling.hwrepo.power_path_resistive_bypass import low_resistance_bypass_issues
    from tests.test_power_path_resistive_bypass import resistive_map, resistive_netlist

    path = (
        resistive_map()
        .paths[0]
        .model_copy(
            update={
                "low_resistance_bypass_parallel_direct": True,
                "low_resistance_bypass_max_ohms": 0.75,
                "low_resistance_bypass_tolerance_fraction": 0.1,
                "low_resistance_bypass_tolerance_basis": "Synthetic",
            }
        )
    )
    observed = resistive_netlist(value="0R8")
    assert any("0.72 ohm" in issue for issue in low_resistance_bypass_issues(path, observed))
    nominal = path.model_copy(update={"low_resistance_bypass_tolerance_fraction": None})
    assert not low_resistance_bypass_issues(nominal, observed)
