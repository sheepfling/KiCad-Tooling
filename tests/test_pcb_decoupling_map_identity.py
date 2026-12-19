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


def test_decoupling_roles_use_exact_net_names() -> None:
    first = requirement()
    model = type(first)
    distinct = model.model_validate(
        {**first.model_dump(), "supply_net": "RAIL", "return_net": "rail"}
    )
    assert distinct.supply_net != distinct.return_net
    with pytest.raises(ValidationError, match="must differ"):
        model.model_validate({**first.model_dump(), "supply_net": "RAIL", "return_net": "RAIL"})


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


@pytest.mark.parametrize("endpoint", ("U1.1.extra", "U1"))
def test_mapped_endpoints_require_one_component_and_one_pad_number(endpoint: str) -> None:
    data = requirement().model_dump()
    with pytest.raises(ValidationError, match="belong"):
        type(requirement()).model_validate({**data, "supply_pad": endpoint})
    cap = requirement().capacitors[0]
    with pytest.raises(ValidationError, match="belong"):
        type(cap).model_validate({**cap.model_dump(), "supply_pad": "C1.1.extra"})
