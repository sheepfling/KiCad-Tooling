"""Check IC-to-capacitor return-pad placement independently of supply placement."""

import pytest

from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from tests.pcb_decoupling_support import coverage_report, mapping, requirement, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


@pytest.mark.parametrize("distance,complete", ((99999, True), (100000, True), (100001, False)))
def test_return_pad_distance_boundary(distance: int, complete: bool) -> None:
    req = requirement(maximum_um=100).model_copy(update={"max_return_pad_distance_um": 100})
    observed = snapshot(distances_nm={"C1": distance})
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert (entry.status == "COMPLETE") is complete
    assert entry.candidates[0].return_pad_distance_squared_nm2 == distance**2


def test_return_pad_limit_uses_same_candidate_as_supply_limit() -> None:
    from kicad_tooling.hwrepo.pcb_decoupling_models import PcbDecouplingCapacitor

    caps = tuple(
        PcbDecouplingCapacitor(
            reference=ref,
            footprint="Synthetic:Cap_0603",
            supply_pad=f"{ref}.1",
            return_pad=f"{ref}.2",
        )
        for ref in ("C1", "C2")
    )
    req = requirement(capacitors=caps, maximum_um=100).model_copy(
        update={"max_return_pad_distance_um": 100}
    )
    observed = snapshot(distances_nm={"C1": 80000, "C2": 80000})
    pads = tuple(
        pad.model_copy(update={"positions_nm": ((500000, 20000),)})
        if pad.pad in {"C1.2", "C2.1"}
        else pad
        for pad in observed.pads
    )
    observed = observed.model_copy(update={"pads": pads})
    assert pcb_decoupling_entries(mapping(req), observed)[0].status == "INCOMPLETE"


def test_return_pad_evidence_is_reported_when_configured() -> None:

    req = requirement().model_copy(update={"max_return_pad_distance_um": 10})
    report = coverage_report(mapping(req), snapshot(), netlist_sha256="f" * 64)
    assert report.entries[0].max_return_pad_distance_um == 10
    assert report.entries[0].status == "INCOMPLETE"
