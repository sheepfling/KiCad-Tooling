"""Reviewed crystal startup margin and evidence validation."""

import pytest

from kicad_tooling.hwrepo.crystal_networks import scan_crystal_network_map
from kicad_tooling.hwrepo.crystal_startup_margin import CrystalStartupMargin
from tests.test_crystal_networks import crystal_map, crystal_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize(("negative", "status"), [(500, "COMPLETE"), (499, "OUT_OF_RANGE")])
def test_startup_margin_boundary_and_replay(negative: float, status: str) -> None:
    mapping = crystal_map()
    margin = CrystalStartupMargin(
        minimum_negative_resistance_magnitude_ohms=negative,
        maximum_crystal_esr_ohms=100,
        minimum_margin_ratio=5,
        conditions="Synthetic supply and temperature range",
        basis="Synthetic characterization",
    )
    network = mapping.networks[0].model_copy(update={"startup_margin": margin})
    entry = scan_crystal_network_map(
        mapping.model_copy(update={"networks": (network,)}), crystal_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == status
    assert entry.calculated_startup_margin_ratio == pytest.approx(negative / 100)
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValueError, match="startup ratio must match"):
        type(entry).model_validate({**entry.model_dump(), "calculated_startup_margin_ratio": 7})
