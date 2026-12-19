"""Reviewed crystal motional power and replay checks."""

import pytest

from kicad_tooling.hwrepo.crystal_drive_level import CrystalDriveLevel
from kicad_tooling.hwrepo.crystal_networks import scan_crystal_network_map
from tests.test_crystal_networks import crystal_map, crystal_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize(("allowance", "status"), [(0.0001, "COMPLETE"), (0.00001, "OUT_OF_RANGE")])
def test_drive_power_and_replay(allowance: float, status: str) -> None:
    mapping = crystal_map()
    drive = CrystalDriveLevel(
        maximum_motional_current_rms_a=0.001,
        maximum_crystal_esr_ohms=50,
        allowable_drive_w=allowance,
        maximum_utilization_fraction=1,
        conditions="Synthetic operating range",
        basis="Synthetic characterization",
    )
    network = mapping.networks[0].model_copy(update={"drive_level": drive})
    entry = scan_crystal_network_map(
        mapping.model_copy(update={"networks": (network,)}), crystal_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == status
    assert entry.calculated_drive_power_w == pytest.approx(0.00005)
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValueError, match="drive power must match"):
        type(entry).model_validate({**entry.model_dump(), "calculated_drive_power_w": 0.00001})
