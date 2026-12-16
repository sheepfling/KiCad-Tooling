"""Shared authored schematic and PCB decoupling declarations must agree."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_pcb_coverage_common import map_sha256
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


def test_required_schematic_match_checks_supply_return_and_capacitors() -> None:
    schematic = ic_decoupling_map()
    requirement = schematic.requirements[0].model_copy(update={"return_pin": "U1.2"})
    schematic = schematic.model_copy(update={"requirements": (requirement,)})
    pcb = _matching_pcb_map().model_copy(update={"require_schematic_match": True})
    assert DesignLintPolicy(ic_decoupling_map=schematic, pcb_decoupling_map=pcb)
    with pytest.raises(ValidationError, match="requires a schematic"):
        DesignLintPolicy(pcb_decoupling_map=pcb)
    with pytest.raises(ValidationError, match="return pin"):
        DesignLintPolicy(ic_decoupling_map=ic_decoupling_map(), pcb_decoupling_map=pcb)
    placement = pcb.requirements[0]
    cap = placement.capacitors[0].model_copy(
        update={"reference": "C2", "supply_pad": "C2.1", "return_pad": "C2.2"}
    )
    changed = pcb.model_copy(
        update={"requirements": (placement.model_copy(update={"capacitors": (cap,)}),)}
    )
    with pytest.raises(ValidationError, match="capacitor C2"):
        DesignLintPolicy(ic_decoupling_map=schematic, pcb_decoupling_map=changed)


def test_default_pcb_map_digest_keeps_legacy_encoding() -> None:
    import hashlib

    pcb = _matching_pcb_map()
    legacy = pcb.model_dump_json(
        exclude={
            "require_schematic_match": True,
            "require_schematic_coverage": True,
            "requirements": {
                0: {
                    "max_return_pad_distance_um",
                    "max_combined_pad_distance_um",
                    "min_return_vias_within_distance",
                    "return_via_kinds",
                    "return_via_spans",
                    "minimum_capacitors",
                    "min_distinct_bank_return_vias",
                    "min_bank_return_via_spacing_um",
                    "pad_distance_mode",
                }
            },
        }
    )
    assert map_sha256(pcb) == hashlib.sha256(legacy.encode()).hexdigest()
    assert map_sha256(pcb.model_copy(update={"require_schematic_match": True})) != map_sha256(pcb)


def test_required_schematic_coverage_rejects_missing_supply_and_capacitor() -> None:
    schematic = ic_decoupling_map(("C1", "C2"))
    req = schematic.requirements[0].model_copy(update={"return_pin": "U1.2"})
    schematic = schematic.model_copy(update={"requirements": (req,)})
    pcb = _matching_pcb_map().model_copy(update={"require_schematic_coverage": True})
    pcb = pcb.model_copy(
        update={"requirements": (pcb.requirements[0].model_copy(update={"selection": "all"}),)}
    )
    with pytest.raises(ValidationError, match="capacitors.*lack schematic coverage"):
        DesignLintPolicy(ic_decoupling_map=schematic, pcb_decoupling_map=pcb)
    other_cap = req.capacitors[0].model_copy(
        update={"reference": "C3", "power_pin": "C3.1", "return_pin": "C3.2"}
    )
    other = req.model_copy(update={"id": "other", "power_pin": "U1.3", "capacitors": (other_cap,)})
    first = req.model_copy(update={"capacitors": (req.capacitors[0],)})
    schematic = schematic.model_copy(update={"requirements": (first, other)})
    with pytest.raises(ValidationError, match="supply U1.3 lacks PCB coverage"):
        DesignLintPolicy(ic_decoupling_map=schematic, pcb_decoupling_map=pcb)


def test_required_schematic_coverage_accepts_all_pairs() -> None:
    schematic = ic_decoupling_map(("C1", "C2"))
    req = schematic.requirements[0].model_copy(update={"return_pin": "U1.2"})
    schematic = schematic.model_copy(update={"requirements": (req,)})
    pcb = _matching_pcb_map().model_copy(update={"require_schematic_coverage": True})
    placement = pcb.requirements[0]
    cap = placement.capacitors[0].model_copy(
        update={"reference": "C2", "supply_pad": "C2.1", "return_pad": "C2.2"}
    )
    pcb = pcb.model_copy(
        update={
            "requirements": (
                placement.model_copy(
                    update={"capacitors": (*placement.capacitors, cap), "selection": "all"}
                ),
            )
        }
    )
    assert DesignLintPolicy(ic_decoupling_map=schematic, pcb_decoupling_map=pcb)
    minimum = pcb.model_copy(
        update={
            "requirements": (
                pcb.requirements[0].model_copy(
                    update={"selection": "minimum", "minimum_capacitors": 2}
                ),
            )
        }
    )
    assert DesignLintPolicy(ic_decoupling_map=schematic, pcb_decoupling_map=minimum)
    insufficient = minimum.model_copy(
        update={
            "requirements": (minimum.requirements[0].model_copy(update={"minimum_capacitors": 1}),)
        }
    )
    with pytest.raises(ValidationError, match="selection.*must be all"):
        DesignLintPolicy(ic_decoupling_map=schematic, pcb_decoupling_map=insufficient)
    optional = pcb.model_copy(
        update={"requirements": (pcb.requirements[0].model_copy(update={"selection": "any"}),)}
    )
    with pytest.raises(ValidationError, match="selection.*must be all"):
        DesignLintPolicy(ic_decoupling_map=schematic, pcb_decoupling_map=optional)
