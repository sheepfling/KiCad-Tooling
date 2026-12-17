"""Project-reviewed current envelopes select deterministic track-width floors."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_track_current_screen import (
    PcbTrackCurrentBand,
    PcbTrackCurrentScreen,
)
from kicad_tooling.hwrepo.pcb_track_width_models import PcbTrackWidthRequirement
from tests.test_pcb_track_width import coach, coverage, mapping, snapshot, track

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def screen(current: float = 1.0) -> PcbTrackCurrentScreen:
    return PcbTrackCurrentScreen(
        basis="Synthetic reviewed table",
        conditions="Synthetic external copper, steady state",
        maximum_expected_current_a=current,
        bands=(
            PcbTrackCurrentBand(maximum_current_a=1.0, minimum_width_um=300),
            PcbTrackCurrentBand(maximum_current_a=2.0, minimum_width_um=500),
        ),
    )


def requirement(current: float = 1.0, floor: int = 250) -> PcbTrackWidthRequirement:
    return PcbTrackWidthRequirement(
        id="rail",
        basis="Synthetic rail",
        net="VDD",
        minimum_width_um=floor,
        current_screen=screen(current),
    )


@pytest.mark.parametrize(("current", "width"), [(0.1, 300), (1.0, 300), (1.001, 500), (2.0, 500)])
def test_inclusive_current_bands_and_fabrication_floor(current: float, width: int) -> None:
    assert requirement(current).effective_minimum_width_um == width
    assert requirement(current, floor=600).effective_minimum_width_um == 600


def test_current_screen_finds_narrow_track_and_preserves_evidence() -> None:
    spec = mapping(requirement(1.5))
    measured = coverage(spec, snapshot(track("001", "VDD", 499_999)))
    report = evaluate(
        "synthetic-width",
        coach(),
        DesignLintPolicy(pcb_track_width_map=spec),
        pcb_track_width_coverage=measured,
    )
    finding = next(item for item in report.findings if item.rule_id == "pcb.minimum_track_width")
    assert finding.evidence["minimum_track_width_um"] == ("500",)
    assert finding.evidence["authored_minimum_track_width_um"] == ("250",)
    assert finding.evidence["maximum_expected_current_a"] == ("1.5",)
    assert finding.evidence["current_screen_conditions"] == (
        "Synthetic external copper, steady state",
    )
    assert len(finding.evidence["current_width_bands_a_um"]) == 2


def test_current_screen_exact_width_control_and_changed_contract() -> None:
    spec = mapping(requirement(1.5))
    measured = coverage(spec, snapshot(track("001", "VDD", 500_000)))
    report = evaluate(
        "synthetic-width",
        coach(),
        DesignLintPolicy(pcb_track_width_map=spec),
        pcb_track_width_coverage=measured,
    )
    assert report.status == "PASS"
    changed = mapping(requirement(1.6))
    stale = evaluate(
        "synthetic-width",
        coach(),
        DesignLintPolicy(pcb_track_width_map=changed),
        pcb_track_width_coverage=measured,
    )
    assert stale.status != "PASS"


def test_invalid_current_envelopes_and_scope_are_rejected() -> None:
    with pytest.raises(ValidationError, match="cover"):
        screen(2.01)
    for bounds in (((1, 300), (1, 500)), ((1, 500), (2, 300))):
        with pytest.raises(ValidationError):
            PcbTrackCurrentScreen(
                basis="Synthetic",
                conditions="Synthetic",
                maximum_expected_current_a=1,
                bands=tuple(
                    PcbTrackCurrentBand(maximum_current_a=a, minimum_width_um=w) for a, w in bounds
                ),
            )
    with pytest.raises(ValidationError, match="exact net"):
        PcbTrackWidthRequirement(
            id="all",
            basis="Synthetic",
            net="*",
            minimum_width_um=250,
            current_screen=screen(),
        )
    with pytest.raises(ValidationError, match="Maximum track width"):
        PcbTrackWidthRequirement(
            id="rail",
            basis="Synthetic",
            net="VDD",
            minimum_width_um=250,
            maximum_width_um=400,
            current_screen=screen(1.5),
        )
