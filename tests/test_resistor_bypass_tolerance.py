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


def test_individual_tolerances_require_complete_unique_evidence() -> None:
    from kicad_tooling.hwrepo.resistor_parallel_chains import (
        parallel_chain_result,
        parallel_resistor_chains,
    )
    from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance

    observed = branch_netlist()
    result = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    limits = tuple(
        ResistorTolerance(reference=f"R{i}", fraction=0.1 if i < 3 else 0, basis="Synthetic")
        for i in range(1, 5)
    )
    status, detail = parallel_chain_result(
        result, 0.77, observed=observed, nets=("A", "B"), tolerances=limits
    )
    assert status == "FAIL"
    assert "0.757895 ohm" in detail
    assert (
        parallel_chain_result(
            result, 1, observed=observed, nets=("A", "B"), tolerances=limits[:-1]
        )[0]
        == "NOT_RUN"
    )
    with pytest.raises(ValidationError, match="unique"):
        FuseBypassScreen(
            maximum_parts=2,
            maximum_resistance_ohm=1,
            basis="Synthetic",
            include_parallel_chains=True,
            resistor_tolerances=(*limits, limits[0]),
        )


def test_individual_tolerances_reject_uniform_combination() -> None:
    from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance

    with pytest.raises(ValidationError, match="without uniform"):
        CapacitorResistiveBypass(
            maximum_parts=2,
            maximum_resistance_ohm=1,
            basis="Synthetic",
            include_parallel_chains=True,
            parallel_tolerance_fraction=0.1,
            parallel_tolerance_basis="Synthetic",
            resistor_tolerances=(
                ResistorTolerance(reference="R1", fraction=0.1, basis="Synthetic"),
            ),
        )


def test_individual_tolerances_reach_capacitor_and_fuse_checks() -> None:
    from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance
    from tests.test_capacitor_parallel_bypass import parallel_fixture

    observed = parallel_fixture()
    limits = (
        ResistorTolerance(reference="R2", fraction=0.1, basis="Synthetic"),
        ResistorTolerance(reference="R3", fraction=0.1, basis="Synthetic"),
    )
    # Increase the bound to include both direct branches in the chain screen.
    screen = CapacitorResistiveBypass(
        maximum_parts=2,
        maximum_resistance_ohm=0.7,
        basis="Synthetic",
        include_parallel_chains=True,
        resistor_tolerances=limits,
    )
    check = capacitor_resistive_bypass_check(
        observed, "cap", "bypass", ("VINPUT", "GND"), screen, frozenset({"R1", "C1"}), True
    )
    assert check.status == "FAIL"
    assert "0.675 ohm" in check.detail
    fuse = FuseBypassScreen.model_validate(screen.model_dump())
    check = parallel_fuse_chain_check(
        observed, ("VINPUT", "GND"), fuse, frozenset({"R1", "C1"}), "fuse"
    )
    assert check.status == "FAIL"


def test_stale_tolerance_reference_cannot_pass() -> None:
    from kicad_tooling.hwrepo.resistor_parallel_chains import (
        parallel_chain_result,
        parallel_resistor_chains,
    )
    from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance

    observed = branch_netlist()
    result = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    limits = tuple(
        ResistorTolerance(reference=f"R{i}", fraction=0.1, basis="Synthetic") for i in range(1, 6)
    )
    assert (
        parallel_chain_result(result, 0, observed=observed, nets=("A", "B"), tolerances=limits)[0]
        == "NOT_RUN"
    )


def test_tolerance_can_bind_reviewed_part_identity() -> None:
    from kicad_tooling.hwrepo.resistor_parallel_chains import (
        parallel_chain_result,
        parallel_resistor_chains,
    )
    from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance

    observed = branch_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                ref: component.model_copy(update={"part_id": f"PART-{ref}"})
                for ref, component in observed.components.items()
            }
        }
    )
    result = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    limits = tuple(
        ResistorTolerance(
            reference=ref,
            fraction=0.1,
            basis="Synthetic",
            expected_part_id=f"PART-{ref}",
            expected_footprint="Synthetic:R",
        )
        for ref in observed.components
    )
    assert (
        parallel_chain_result(result, 1, observed=observed, nets=("A", "B"), tolerances=limits)[0]
        == "FAIL"
    )
    changed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": observed.components["R1"].model_copy(update={"part_id": "OTHER"}),
            }
        }
    )
    assert (
        parallel_chain_result(result, 1, observed=changed, nets=("A", "B"), tolerances=limits)[0]
        == "NOT_RUN"
    )
    with pytest.raises(ValidationError, match="both part ID and footprint"):
        ResistorTolerance(
            reference="R1", fraction=0.1, basis="Synthetic", expected_part_id="PART-R1"
        )


def test_temperature_loss_uses_reviewed_reference_resistance() -> None:
    from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance

    limit = ResistorTolerance(
        reference="R1",
        fraction=0.01,
        basis="Synthetic tolerance",
        temperature_coefficient_ppm_per_c=100,
        maximum_temperature_excursion_c=100,
        temperature_basis="Synthetic absolute coefficient and reference temperature",
    )
    assert limit.minimum_fractional_resistance_loss() == Fraction(1, 50)
    with pytest.raises(ValidationError, match="below one"):
        ResistorTolerance(
            reference="R1",
            fraction=0.5,
            basis="Synthetic",
            temperature_coefficient_ppm_per_c=5000,
            maximum_temperature_excursion_c=100,
            temperature_basis="Synthetic",
        )


@pytest.mark.parametrize(
    "thermal",
    [
        {"temperature_coefficient_ppm_per_c": 100},
        {"maximum_temperature_excursion_c": 50, "temperature_basis": "Synthetic"},
        {
            "temperature_coefficient_ppm_per_c": -1,
            "maximum_temperature_excursion_c": 50,
            "temperature_basis": "Synthetic",
        },
    ],
)
def test_temperature_bounds_require_complete_nonnegative_inputs(thermal) -> None:
    from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance

    with pytest.raises(ValidationError):
        ResistorTolerance(reference="R1", fraction=0.01, basis="Synthetic", **thermal)


def test_temperature_loss_changes_parallel_threshold() -> None:
    from kicad_tooling.hwrepo.resistor_parallel_chains import (
        parallel_chain_result,
        parallel_resistor_chains,
    )
    from kicad_tooling.hwrepo.resistor_tolerance_models import ResistorTolerance

    observed = branch_netlist()
    result = parallel_resistor_chains(observed, ("A", "B"), 2, frozenset())
    limits = tuple(
        ResistorTolerance(
            reference=ref,
            fraction=0.01,
            basis="Synthetic",
            temperature_coefficient_ppm_per_c=100,
            maximum_temperature_excursion_c=100,
            temperature_basis="Synthetic temperature range",
        )
        for ref in observed.components
    )
    assert parallel_chain_result(result, 0.79)[0] == "PASS"
    status, detail = parallel_chain_result(
        result, 0.79, observed=observed, nets=("A", "B"), tolerances=limits
    )
    assert status == "FAIL"
    assert "0.784 ohm" in detail
