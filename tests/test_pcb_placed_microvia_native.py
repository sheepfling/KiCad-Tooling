"""Exercise the placed microvia rule with pinned native snapshots."""

import os

import pytest

from kicad_tooling.ci_hosted_pcb_placed_microvia import (
    PlacedViaNativeResults,
    placed_microvia_native_lane,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_pad_via_span import PcbPadViaSpan, pad_via_span_observation
from kicad_tooling.hwrepo.pcb_placed_microvia_annular import (
    PcbPlacedMicroviaAnnularMap,
    undersized_placed_microvia_annuli,
)
from kicad_tooling.hwrepo.pcb_placed_microvia_diameter import (
    PcbPlacedMicroviaDiameterMap,
    undersized_placed_microvias,
)
from kicad_tooling.hwrepo.pcb_placed_microvia_drill import (
    PcbPlacedMicroviaDrillMap,
    undersized_placed_microvia_drills,
)
from kicad_tooling.hwrepo.pcb_placed_via_annular import (
    PcbPlacedViaAnnularMap,
    undersized_placed_via_annuli,
)
from kicad_tooling.hwrepo.pcb_placed_via_aspect import (
    PcbPlacedViaAspectMap,
    PcbPlacedViaAspectRequirement,
    excessive_placed_via_aspects,
)
from kicad_tooling.hwrepo.pcb_placed_via_diameter import (
    PcbPlacedViaDiameterMap,
    undersized_placed_via_diameters,
)
from kicad_tooling.hwrepo.pcb_placed_via_drill import (
    PcbPlacedViaDrillMap,
    undersized_placed_via_drills,
)
from kicad_tooling.hwrepo.pcb_required_via_span import (
    PcbRequiredViaSpan,
    PcbRequiredViaSpanMap,
    missing_required_via_spans,
)
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_PCB_PLACED_MICROVIA") != "1",
        reason="Pinned native placed microvia acceptance lane",
    ),
]


@pytest.fixture(scope="module", params=("10.0.0", "10.0.5"))
def native_placed_via_results(
    tmp_path_factory: pytest.TempPathFactory, request: pytest.FixtureRequest
) -> PlacedViaNativeResults:
    version = str(request.param)
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path_factory.mktemp("placed-via"),
        DesignLintPolicy(),
        kicad_version=version,
        image=image,
    )
    return placed_microvia_native_lane(
        root, project="controller", image=image, log=HostedLog(root, version)
    )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_microvia_diameter_below_minimum")
def test_native_placed_microvia_boundary(native_placed_via_results: PlacedViaNativeResults) -> None:
    snapshot = native_placed_via_results.first
    micro = next(v for v in snapshot.vias if v.kind == "micro")
    assert (micro.x_nm, micro.y_nm) == (10_000_000, 5_000_000)
    assert tuple((w.layer, w.diameter_nm) for w in micro.layer_widths) == (
        ("F.Cu", 800_000),
        ("In1.Cu", 800_000),
    )
    for minimum, expected in ((800_000, ()), (800_001, (micro,))):
        assert (
            undersized_placed_microvias(
                snapshot,
                PcbPlacedMicroviaDiameterMap(
                    basis="Synthetic native diameter boundary", minimum_diameter_nm=minimum
                ),
            )
            == expected
        )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_microvia_drill_below_minimum")
def test_native_placed_microvia_drill_boundary(
    native_placed_via_results: PlacedViaNativeResults,
) -> None:
    snapshot = native_placed_via_results.first
    micro = next(v for v in snapshot.vias if v.kind == "micro")
    assert micro.drill_nm == 100_000
    for minimum, expected in ((100_000, ()), (100_001, (micro,))):
        assert (
            undersized_placed_microvia_drills(
                snapshot,
                PcbPlacedMicroviaDrillMap(
                    basis="Synthetic native drill boundary", minimum_drill_nm=minimum
                ),
            )
            == expected
        )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_microvia_annular_below_minimum")
def test_native_placed_microvia_annular_boundary(
    native_placed_via_results: PlacedViaNativeResults,
) -> None:
    snapshot = native_placed_via_results.first
    micro = next(v for v in snapshot.vias if v.kind == "micro")
    for minimum, expected in ((350_000, ()), (350_001, (micro,))):
        assert (
            undersized_placed_microvia_annuli(
                snapshot,
                PcbPlacedMicroviaAnnularMap(
                    basis="Synthetic native annulus boundary", minimum_annular_width_nm=minimum
                ),
            )
            == expected
        )


def _selected(snapshot: PcbConnectivitySnapshot) -> tuple[PcbViaObservation, ...]:
    return tuple(
        sorted((v for v in snapshot.vias if v.kind in {"blind", "buried"}), key=lambda v: v.id)
    )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_via_annular_below_minimum")
def test_native_placed_via_annular_boundary(
    native_placed_via_results: PlacedViaNativeResults,
) -> None:
    snapshot = native_placed_via_results.first
    for minimum, expected in ((250_000, ()), (250_001, _selected(snapshot))):
        assert (
            undersized_placed_via_annuli(
                snapshot,
                PcbPlacedViaAnnularMap(
                    basis="Synthetic native annulus boundary",
                    kinds=("blind", "buried"),
                    minimum_annular_width_nm=minimum,
                ),
            )
            == expected
        )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_via_drill_below_minimum")
def test_native_placed_via_drill_boundary(
    native_placed_via_results: PlacedViaNativeResults,
) -> None:
    snapshot = native_placed_via_results.first
    for minimum, expected in ((300_000, ()), (300_001, _selected(snapshot))):
        assert (
            undersized_placed_via_drills(
                snapshot,
                PcbPlacedViaDrillMap(
                    basis="Synthetic native drill boundary",
                    kinds=("blind", "buried"),
                    minimum_drill_nm=minimum,
                ),
            )
            == expected
        )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_via_diameter_below_minimum")
def test_native_placed_via_diameter_boundary(
    native_placed_via_results: PlacedViaNativeResults,
) -> None:
    snapshot = native_placed_via_results.first
    for minimum, expected in ((800_000, ()), (800_001, _selected(snapshot))):
        assert (
            undersized_placed_via_diameters(
                snapshot,
                PcbPlacedViaDiameterMap(
                    basis="Synthetic native diameter boundary",
                    kinds=("blind", "buried"),
                    minimum_diameter_nm=minimum,
                ),
            )
            == expected
        )


@pytest.mark.design_lint_rule(rule_id="pcb.placed_via_aspect_ratio_exceeded")
def test_native_placed_via_aspect_boundary(
    native_placed_via_results: PlacedViaNativeResults,
) -> None:
    snapshot = native_placed_via_results.first
    blind = next(v for v in snapshot.vias if v.kind == "blind")
    for depth, expected in ((2400, ()), (2401, (blind,))):
        requirement = PcbPlacedViaAspectMap(
            basis="Synthetic native aspect boundary",
            spans=(
                PcbPlacedViaAspectRequirement(
                    kind="blind",
                    start_layer="In2.Cu",
                    end_layer="B.Cu",
                    drill_depth_um=depth,
                    maximum_ratio_milli=8000,
                ),
            ),
        )
        assert excessive_placed_via_aspects(snapshot, requirement) == expected


@pytest.mark.design_lint_rule(rule_id="pcb.required_via_span_missing")
def test_native_required_via_span_boundary(
    native_placed_via_results: PlacedViaNativeResults,
) -> None:
    snapshot = native_placed_via_results.first
    requirement = PcbRequiredViaSpan(
        id="return-transition",
        basis="Synthetic native transition",
        net="RETURN",
        kind="micro",
        start_layer="F.Cu",
        end_layer="In1.Cu",
        minimum_count=1,
    )
    micro = next(v for v in snapshot.vias if v.kind == "micro")
    assert (
        missing_required_via_spans(
            snapshot, PcbRequiredViaSpanMap(basis="Synthetic boundary", requirements=(requirement,))
        )
        == ()
    )
    missing = requirement.model_copy(update={"minimum_count": 2})
    assert missing_required_via_spans(
        snapshot, PcbRequiredViaSpanMap(basis="Synthetic fault", requirements=(missing,))
    ) == ((missing, (micro,)),)


@pytest.mark.design_lint_rule(rule_id="pcb.pad_via_span_incomplete")
def test_native_pad_via_span_boundary(native_placed_via_results: PlacedViaNativeResults) -> None:
    snapshot = native_placed_via_results.first
    requirement = PcbPadViaSpan(
        id="pad-transition",
        basis="Synthetic native pad transition",
        pad="J1.1",
        footprint="Synthetic:TestPad",
        net="RETURN",
        kind="micro",
        start_layer="F.Cu",
        end_layer="In1.Cu",
        minimum_count=1,
    )
    _, connected, valid = pad_via_span_observation(snapshot, requirement)
    assert valid and len(connected) == 1 and connected[0].kind == "micro"
    _, _, valid = pad_via_span_observation(
        snapshot, requirement.model_copy(update={"footprint": "Synthetic:Other"})
    )
    assert not valid
    _, connected, valid = pad_via_span_observation(
        snapshot, requirement.model_copy(update={"minimum_count": 2})
    )
    assert valid and len(connected) == 1
    for limit, expected_count in ((5_000_000, 1), (4_999_999, 0)):
        _, nearby, valid = pad_via_span_observation(
            snapshot, requirement.model_copy(update={"maximum_center_distance_nm": limit})
        )
        assert valid and len(nearby) == expected_count
