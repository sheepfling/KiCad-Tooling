"""Count distinct native-connected return vias across a mapped capacitor bank."""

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
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


def test_shared_return_via_counts_once_for_the_bank() -> None:
    caps = tuple(
        PcbDecouplingCapacitor(
            reference=ref, footprint=CAP, supply_pad=f"{ref}.1", return_pad=f"{ref}.2"
        )
        for ref in ("C1", "C2")
    )
    req = requirement(capacitors=caps, selection="all", maximum_return_via_um=40).model_copy(
        update={"min_distinct_bank_return_vias": 2}
    )
    observed = snapshot(
        distances_nm={"C1": 80000, "C2": 80000}, return_vias_nm={"C1": ((80000, 20000),)}
    )
    shared = observed.vias[0].id
    observed = observed.model_copy(
        update={
            "pads": tuple(
                pad.model_copy(update={"connected_vias": (shared,)}) if pad.pad == "C2.2" else pad
                for pad in observed.pads
            )
        }
    )
    failed = pcb_decoupling_entries(mapping(req), observed)[0]
    assert failed.status == "INCOMPLETE"
    assert any("distinct nearby" in issue for issue in failed.issues)
    extra = observed.vias[0].model_copy(update={"id": "e" * 64, "x_nm": 100000})
    expanded = observed.model_copy(
        update={
            "vias": (*observed.vias, extra),
            "pads": tuple(
                pad.model_copy(update={"connected_vias": (extra.id,)}) if pad.pad == "C2.2" else pad
                for pad in observed.pads
            ),
        }
    )
    assert pcb_decoupling_entries(mapping(req), expanded)[0].status == "COMPLETE"
    coincident = expanded.model_copy(
        update={"vias": (observed.vias[0], extra.model_copy(update={"x_nm": 80000}))}
    )
    assert pcb_decoupling_entries(mapping(req), coincident)[0].status == "INCOMPLETE"
    spaced = req.model_copy(update={"min_bank_return_via_spacing_um": 20})
    assert pcb_decoupling_entries(mapping(spaced), expanded)[0].status == "COMPLETE"
    tighter = spaced.model_copy(update={"min_bank_return_via_spacing_um": 21})
    assert pcb_decoupling_entries(mapping(tighter), expanded)[0].status == "INCOMPLETE"


def test_bank_via_minimum_requires_all_selection_and_radius() -> None:
    for changes in (
        {"min_distinct_bank_return_vias": 2},
        {"min_distinct_bank_return_vias": 2, "selection": "all"},
        {"min_distinct_bank_return_vias": 2, "max_return_via_distance_um": 40},
    ):
        with pytest.raises(ValidationError, match="requires all selection"):
            PcbDecouplingRequirement.model_validate({**requirement().model_dump(), **changes})
