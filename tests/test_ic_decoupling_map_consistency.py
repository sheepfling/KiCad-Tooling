"""Shared authored schematic and PCB decoupling declarations must agree."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_decoupling_models import PcbDecouplingMap
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map
from tests.pcb_decoupling_support import mapping, requirement

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.pcb_lint,
    pytest.mark.rule_gate_integrity,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


def _matching_pcb_map() -> PcbDecouplingMap:
    original = requirement()
    cap = original.capacitors[0].model_copy(update={"footprint": "Synthetic:0603"})
    return mapping(
        original.model_copy(
            update={
                "ic_footprint": "Synthetic:QFN",
                "supply_net": "+3V3",
                "capacitors": (cap,),
            }
        )
    )


def test_matching_maps_and_independent_configuration_are_valid() -> None:
    schematic = ic_decoupling_map()
    pcb = _matching_pcb_map()
    assert DesignLintPolicy(ic_decoupling_map=schematic, pcb_decoupling_map=pcb)
    assert DesignLintPolicy(ic_decoupling_map=schematic)
    assert DesignLintPolicy(pcb_decoupling_map=pcb)


@pytest.mark.parametrize(
    "changes,reason",
    (
        ({"supply_net": "+5V"}, "net for U1.1"),
        ({"return_net": "GND_ISO"}, "net for C1.2"),
        ({"ic_footprint": "Synthetic:Other"}, "footprint for U1"),
    ),
)
def test_contradictory_maps_are_rejected(changes: dict[str, str], reason: str) -> None:
    pcb = _matching_pcb_map()
    modified = pcb.requirements[0].model_copy(update=changes)
    with pytest.raises(ValidationError, match=reason):
        DesignLintPolicy(
            ic_decoupling_map=ic_decoupling_map(), pcb_decoupling_map=mapping(modified)
        )


def test_reversed_capacitor_pad_assignment_is_rejected() -> None:
    pcb = _matching_pcb_map()
    original = pcb.requirements[0]
    cap = original.capacitors[0].model_copy(update={"supply_pad": "C1.2", "return_pad": "C1.1"})
    with pytest.raises(ValidationError, match="net for C1.2"):
        DesignLintPolicy(
            ic_decoupling_map=ic_decoupling_map(),
            pcb_decoupling_map=mapping(original.model_copy(update={"capacitors": (cap,)})),
        )


def test_shared_pcb_capacitor_cannot_have_conflicting_rail_assignments() -> None:
    pcb = _matching_pcb_map()
    first = pcb.requirements[0]
    second = first.model_copy(update={"id": "second", "supply_pad": "U1.3", "supply_net": "+5V"})
    with pytest.raises(ValidationError, match="net for C1.1"):
        DesignLintPolicy(pcb_decoupling_map=mapping(first, second))


def test_shared_pcb_capacitor_on_same_rail_is_valid() -> None:
    pcb = _matching_pcb_map()
    first = pcb.requirements[0]
    second = first.model_copy(update={"id": "second", "supply_pad": "U1.3"})
    assert DesignLintPolicy(pcb_decoupling_map=mapping(first, second))
