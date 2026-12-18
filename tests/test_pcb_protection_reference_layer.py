"""Reviewed protection vias must reach the requested copper layer."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbViaLayerWidth
from kicad_tooling.hwrepo.pcb_protection_path import pcb_protection_path_entries
from kicad_tooling.hwrepo.pcb_protection_path_models import PcbProtectionPathRequirement
from tests.test_pcb_protection_path import mapping, requirement, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def _mapped(layer: str) -> PcbProtectionPathRequirement:
    base = requirement()
    return type(base).model_validate({**base.model_dump(), "reference_via_layer": layer})


def test_reference_layer_requires_count_and_canonical_name() -> None:
    with pytest.raises(ValidationError, match="canonical copper layer"):
        _mapped("Inner1")
    base = requirement(minimum_reference_vias=None, reference_via_radius_um=None)
    with pytest.raises(ValidationError, match="requires a via count"):
        type(base).model_validate({**base.model_dump(), "reference_via_layer": "B.Cu"})


def test_missing_layer_evidence_remains_incomplete() -> None:
    entry = pcb_protection_path_entries(mapping(_mapped("B.Cu")), snapshot())[0]
    assert entry.status == "INCOMPLETE"
    assert entry.reference_vias_within_radius is None
    assert any("schema 18" in issue for issue in entry.issues)


@pytest.mark.parametrize(
    ("layer", "count", "status"), (("F.Cu", 2, "COMPLETE"), ("B.Cu", 0, "INCOMPLETE"))
)
def test_only_vias_spanning_reviewed_layer_count(layer: str, count: int, status: str) -> None:
    evidence = snapshot()
    vias = tuple(
        via.model_copy(
            update={
                "layer_widths": tuple(
                    PcbViaLayerWidth(layer=name, diameter_nm=600_000) for name in ("F.Cu", "In1.Cu")
                )
            }
        )
        for via in evidence.vias
    )
    evidence = evidence.model_copy(
        update={
            "schema_version": "18",
            "copper_layers": ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"),
            "vias": vias,
        }
    )
    entry = pcb_protection_path_entries(mapping(_mapped(layer)), evidence)[0]
    assert entry.reference_vias_within_radius == count
    assert entry.reference_via_layer == layer
    assert entry.status == status


def test_distinct_centers_do_not_count_coincident_via_records_twice() -> None:
    evidence = snapshot()
    first, second = evidence.vias
    evidence = evidence.model_copy(
        update={"vias": (first, second.model_copy(update={"x_nm": first.x_nm, "y_nm": first.y_nm}))}
    )
    base = requirement()
    distinct = PcbProtectionPathRequirement.model_validate(
        {**base.model_dump(), "require_distinct_via_centers": True}
    )
    assert pcb_protection_path_entries(mapping(base), evidence)[0].reference_vias_within_radius == 2
    entry = pcb_protection_path_entries(mapping(distinct), evidence)[0]
    assert entry.reference_vias_within_radius == 1
    assert entry.status == "INCOMPLETE"
    assert entry.require_distinct_via_centers


def test_distinct_centers_require_a_count() -> None:
    base = requirement(minimum_reference_vias=None, reference_via_radius_um=None)
    with pytest.raises(ValidationError, match="require a reference via count"):
        PcbProtectionPathRequirement.model_validate(
            {**base.model_dump(), "require_distinct_via_centers": True}
        )
