"""Keep via-family evidence independent of unrelated routing dimensions."""

import json

import pytest

from kicad_tooling.hwrepo.pcb_netclass_annular_floor import netclass_annuli_below_floor
from kicad_tooling.hwrepo.pcb_netclass_diff_pair_width import netclass_diff_pair_widths_below_floor
from kicad_tooling.hwrepo.pcb_netclass_drill_floor import netclass_drills_below_floor
from kicad_tooling.hwrepo.pcb_netclass_via_annulus import nonpositive_netclass_annuli
from kicad_tooling.hwrepo.pcb_netclass_via_diameter import netclass_via_diameters_below_floor

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def test_unrelated_dimension_does_not_hide_via_findings() -> None:
    document = json.dumps(
        {
            "net_settings": {
                "classes": [
                    {"name": "A", "via_diameter": 0.3, "via_drill": 0.25, "track_width": "invalid"}
                ]
            },
            "board": {
                "design_settings": {
                    "rules": {"min_via_diameter": 0.4, "min_via_annular_width": 0.05}
                }
            },
        }
    )
    assert netclass_via_diameters_below_floor(document)[0].diameter_nm == 300_000
    assert netclass_annuli_below_floor(document)[0].drill_nm == 250_000


def test_invalid_microvia_does_not_hide_through_via_inventory() -> None:
    from kicad_tooling.hwrepo.pcb_netclass_references import netclass_via_defaults

    document = '{"net_settings":{"classes":[{"name":"A","via_diameter":0.2,"via_drill":0.3,"microvia_drill":"invalid"}]}}'
    assert netclass_via_defaults(document) == (("A", 0.2, 0.3),)
    with pytest.raises(ValueError):
        netclass_via_defaults(document, micro=True)


def test_nonpositive_annulus_preserves_both_families() -> None:
    document = '{"net_settings":{"classes":[{"name":"A","via_diameter":0.2,"via_drill":0.3,"microvia_diameter":0.1,"microvia_drill":0.1}]}}'
    assert [item.via_kind for item in nonpositive_netclass_annuli(document)] == ["through", "micro"]


def test_width_and_drill_ignore_unrelated_dimensions() -> None:
    document = json.dumps(
        {
            "net_settings": {
                "classes": [
                    {"name": "A", "diff_pair_width": 0.1, "via_drill": 0.1, "clearance": "invalid"}
                ]
            },
            "board": {
                "design_settings": {
                    "rules": {"min_track_width": 0.2, "min_through_hole_diameter": 0.2}
                }
            },
        }
    )
    assert netclass_diff_pair_widths_below_floor(document)[0].width_nm == 100_000
    assert netclass_drills_below_floor(document)[0].drill_nm == 100_000
