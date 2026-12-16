"""Validate shared component identities in a standalone PCB decoupling map."""

import pytest
from pydantic import ValidationError

from tests.pcb_decoupling_support import mapping, requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


def test_shared_capacitor_requires_consistent_net_and_footprint() -> None:
    first = requirement()
    second = requirement(id="second", supply_pad="U1.3", return_pad="U1.4")
    valid = mapping(first, second)
    assert type(valid).model_validate(valid.model_dump()) == valid
    cap = second.capacitors[0]
    for changed, message in (
        (second.model_copy(update={"supply_net": "OTHER"}), "net for"),
        (
            second.model_copy(
                update={"capacitors": (cap.model_copy(update={"footprint": "Other"}),)}
            ),
            "footprints",
        ),
    ):
        with pytest.raises(ValidationError, match=message):
            type(valid).model_validate({**valid.model_dump(), "requirements": (first, changed)})


def test_ic_cannot_be_its_own_or_another_ics_capacitor() -> None:
    first = requirement()
    cap = first.capacitors[0].model_copy(
        update={
            "reference": "U1",
            "supply_pad": "U1.5",
            "return_pad": "U1.6",
            "footprint": first.ic_footprint,
        }
    )
    changed = first.model_copy(update={"capacitors": (cap,)})
    with pytest.raises(ValidationError, match="mapped IC cannot"):
        type(mapping()).model_validate({"basis": "Synthetic", "requirements": (changed,)})
