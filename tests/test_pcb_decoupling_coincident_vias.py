"""Coincident native vias cannot satisfy a distinct nearby-via count."""

import pytest

from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from tests.pcb_decoupling_support import mapping, requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


@pytest.mark.parametrize(
    ("second_x", "status", "count"), ((80000, "INCOMPLETE", 1), (80001, "COMPLETE", 2))
)
def test_coincident_vias_count_once(second_x, status, count):
    req = requirement(maximum_return_via_um=40).model_copy(
        update={"min_return_vias_within_distance": 2}
    )
    observed = snapshot(
        distances_nm={"C1": 80000},
        return_vias_nm={"C1": ((80000, 20000), (second_x, 20000))},
    )
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == status
    assert len(entry.candidates[0].nearby_return_via_ids) == count
