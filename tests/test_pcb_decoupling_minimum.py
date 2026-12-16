"""Exercise authored minimum counts for alternative PCB decoupling capacitors."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from kicad_tooling.hwrepo.pcb_decoupling_models import (
    PcbDecouplingCapacitor,
    PcbDecouplingRequirement,
)
from tests.pcb_decoupling_support import CAP, mapping, requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


def test_minimum_selects_nearest_acceptable_candidates_deterministically() -> None:
    caps = tuple(
        PcbDecouplingCapacitor(
            reference=ref, footprint=CAP, supply_pad=f"{ref}.1", return_pad=f"{ref}.2"
        )
        for ref in ("C3", "C2", "C1")
    )
    req = requirement(capacitors=caps, maximum_um=100).model_copy(
        update={"selection": "minimum", "minimum_capacitors": 2}
    )
    observed = snapshot(distances_nm={"C1": 50000, "C2": 100000, "C3": 100001})
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == "COMPLETE"
    assert entry.selected_capacitors == ("C1", "C2")
    failed = pcb_decoupling_entries(
        mapping(req.model_copy(update={"minimum_capacitors": 3})), observed
    )[0]
    assert failed.status == "INCOMPLETE"
    assert failed.selected_capacitors == ("C1", "C2")
    assert "2 mapped capacitors meet all placement limits; the project requires 3" in failed.issues


def test_minimum_count_must_be_authored_and_within_inventory() -> None:
    data = requirement().model_dump()
    for changes in (
        {"selection": "minimum"},
        {"selection": "minimum", "minimum_capacitors": 2},
        {"selection": "all", "minimum_capacitors": 1},
    ):
        with pytest.raises(ValidationError, match="Minimum selection"):
            PcbDecouplingRequirement.model_validate({**data, **changes})
