"""Track-width review remains independent of unrelated class dimensions."""

import pytest

from kicad_tooling.hwrepo.pcb_netclass_clearance import netclass_clearances_below_floor
from kicad_tooling.hwrepo.pcb_netclass_track_width import under_minimum_netclass_track_widths

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def test_invalid_via_dimension_does_not_hide_track_width() -> None:
    document = (
        '{"net_settings":{"classes":[{"name":"A","track_width":0.1,"via_drill":"invalid"}]},'
        '"board":{"design_settings":{"rules":{"min_track_width":0.2}}}}'
    )
    (finding,) = under_minimum_netclass_track_widths(document)
    assert (finding.name, finding.width_nm, finding.minimum_nm) == ("A", 100_000, 200_000)


def test_invalid_unrelated_dimension_does_not_hide_clearance() -> None:
    document = (
        '{"net_settings":{"classes":[{"name":"A","clearance":0.1,"track_width":"invalid"}]},'
        '"board":{"design_settings":{"rules":{"min_clearance":0.2}}}}'
    )
    (finding,) = netclass_clearances_below_floor(document)
    assert (finding.name, finding.clearance_nm, finding.minimum_nm) == ("A", 100_000, 200_000)
