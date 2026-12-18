"""Layer-specific thermal-via dimensions use the narrowest native copper land."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import evaluate_pcb_thermal_via_requirement
from tests.pcb_thermal_via_support import requirement, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def test_layer_specific_dimensions_require_native_widths() -> None:
    spec = requirement(minimum=1).model_copy(
        update={"require_layer_specific_via_dimensions": True, "minimum_via_annular_ring_um": 100}
    )
    observed = snapshot()
    entry = evaluate_pcb_thermal_via_requirement(spec, observed, {("u1", "1"): "PGND"})
    assert entry.status == "INCOMPLETE"
    assert {via.disposition for via in entry.vias} == {"VIA_LAYER_WIDTHS_UNAVAILABLE"}


@pytest.mark.parametrize(("bottom", "status"), ((500_000, "COMPLETE"), (499_999, "INCOMPLETE")))
def test_narrowest_layer_annular_boundary(bottom: int, status: str) -> None:
    spec = requirement(minimum=1).model_copy(
        update={"require_layer_specific_via_dimensions": True, "minimum_via_annular_ring_um": 100}
    )
    observed = snapshot(connected_offsets_nm=((500_000, 0),))
    via = observed.vias[0].model_copy(
        update={
            "layer_widths": (
                PcbViaLayerWidth(layer="F.Cu", diameter_nm=600_000),
                PcbViaLayerWidth(layer="B.Cu", diameter_nm=bottom),
            )
        }
    )
    observed = observed.model_copy(update={"schema_version": "18", "vias": (via,)})
    entry = evaluate_pcb_thermal_via_requirement(spec, observed, {("u1", "1"): "PGND"})
    assert entry.status == status
    assert entry.vias[0].layer_widths == via.layer_widths
    assert entry.vias[0].disposition == (
        "COUNTED" if status == "COMPLETE" else "VIA_ANNULAR_RING_BELOW_MINIMUM"
    )


def test_thermal_drill_bounds_must_be_ordered() -> None:
    spec = requirement()
    with pytest.raises(ValidationError, match="drill minimum cannot exceed maximum"):
        type(spec).model_validate(
            {**spec.model_dump(), "minimum_via_drill_um": 301, "maximum_via_drill_um": 300}
        )


@pytest.mark.parametrize(("maximum", "status"), ((300, "COMPLETE"), (299, "INCOMPLETE")))
def test_thermal_maximum_drill_is_inclusive(maximum: int, status: str) -> None:
    spec = requirement(minimum=1).model_copy(update={"maximum_via_drill_um": maximum})
    entry = evaluate_pcb_thermal_via_requirement(spec, snapshot(), {("u1", "1"): "PGND"})
    assert entry.status == status
    assert all(
        via.disposition == ("COUNTED" if status == "COMPLETE" else "VIA_DRILL_ABOVE_MAXIMUM")
        for via in entry.vias
    )
