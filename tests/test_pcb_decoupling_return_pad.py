"""Check IC-to-capacitor return-pad placement independently of supply placement."""

import pytest

from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from kicad_tooling.hwrepo.pcb_decoupling_distance import combined_center_distance_within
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


@pytest.mark.parametrize(
    "first,second,limit,expected",
    ((9, 16, 7, True), (9, 16, 6, False), (2, 2, 2, False), (2, 2, 3, True), (0, 25, 5, True)),
)
def test_combined_center_distance_exact_integer_boundary(
    first: int, second: int, limit: int, expected: bool
) -> None:
    assert combined_center_distance_within(first, second, limit) is expected


def test_combined_distance_requires_both_sides_of_same_capacitor() -> None:
    req = requirement(maximum_um=100).model_copy(update={"max_combined_pad_distance_um": 150})
    observed = snapshot(distances_nm={"C1": 80000})
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == "INCOMPLETE"
    assert any("combined center-distance" in issue for issue in entry.issues)
    relaxed = req.model_copy(update={"max_combined_pad_distance_um": 160})
    assert pcb_decoupling_entries(mapping(relaxed), observed)[0].status == "COMPLETE"


def test_farthest_mode_detects_distant_physical_pad_on_same_pin() -> None:
    observed = snapshot(distances_nm={"C1": 80000})
    pads = tuple(
        pad.model_copy(update={"positions_nm": (*pad.positions_nm, (500000, 20000))})
        if pad.pad == "C1.2"
        else pad
        for pad in observed.pads
    )
    observed = observed.model_copy(update={"pads": pads})
    req = requirement().model_copy(update={"max_return_pad_distance_um": 100})
    assert pcb_decoupling_entries(mapping(req), observed)[0].status == "COMPLETE"
    strict = req.model_copy(update={"pad_distance_mode": "farthest"})
    entry = pcb_decoupling_entries(mapping(strict), observed)[0]
    assert entry.status == "INCOMPLETE"
    assert entry.candidates[0].return_pad_distance_squared_nm2 == 500000**2


def test_candidate_reports_each_failed_authored_limit() -> None:
    req = requirement(maximum_um=70, maximum_return_via_um=10).model_copy(
        update={"max_return_pad_distance_um": 70, "max_combined_pad_distance_um": 150}
    )
    observed = snapshot(distances_nm={"C1": 80000}, return_vias_nm={"C1": ((180000, 20000),)})
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == "INCOMPLETE"
    issues = entry.candidates[0].issues
    assert any("C1 supply-pad" in issue for issue in issues)
    assert any("C1 return-pad" in issue for issue in issues)
    assert any("C1 return-via" in issue for issue in issues)
    assert any("C1 combined" in issue for issue in issues)
    control = req.model_copy(
        update={
            "max_distance_um": 80,
            "max_return_pad_distance_um": 80,
            "max_return_via_distance_um": 100,
            "max_combined_pad_distance_um": 160,
        }
    )
    accepted = pcb_decoupling_entries(mapping(control), observed)[0]
    assert accepted.status == "COMPLETE"
    assert accepted.candidates[0].issues == ()


@pytest.mark.parametrize("endpoint", ("U1.1", "U1.2", "C1.1", "C1.2"))
def test_single_center_mode_rejects_ambiguous_or_missing_centers(endpoint: str) -> None:
    req = requirement().model_copy(update={"pad_distance_mode": "single"})
    observed = snapshot()
    assert pcb_decoupling_entries(mapping(req), observed)[0].status == "COMPLETE"
    for positions in ((), ((0, 0), (500000, 0))):
        altered = observed.model_copy(
            update={
                "pads": tuple(
                    pad.model_copy(update={"positions_nm": positions})
                    if pad.pad == endpoint
                    else pad
                    for pad in observed.pads
                )
            }
        )
        entry = pcb_decoupling_entries(mapping(req), altered)[0]
        assert entry.status == "INCOMPLETE"
        assert not entry.candidates[0].eligible
        assert any(
            endpoint in issue and "exactly one" in issue for issue in entry.candidates[0].issues
        )
