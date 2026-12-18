"""Via proximity requires an unambiguous physical return pad."""

import pytest

from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from tests.pcb_decoupling_support import mapping, requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


@pytest.mark.parametrize("physical_count", (1, 2))
def test_via_distance_requires_one_physical_return_pad(physical_count):
    observed = snapshot(distances_nm={"C1": 80000}, return_vias_nm={"C1": ((90000, 20000),)})
    observed = observed.model_copy(
        update={
            "pads": tuple(
                pad.model_copy(update={"physical_count": physical_count})
                if pad.pad == "C1.2"
                else pad
                for pad in observed.pads
            )
        }
    )
    entry = pcb_decoupling_entries(mapping(requirement(maximum_return_via_um=40)), observed)[0]
    assert (entry.status == "COMPLETE") == (physical_count == 1)
    if physical_count == 2:
        assert entry.candidates[0].return_via_distance_nm is None
        assert any(
            "exactly one physical pad center" in issue for issue in entry.candidates[0].issues
        )
