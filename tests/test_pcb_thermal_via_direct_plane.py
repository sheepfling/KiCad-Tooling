"""Check project-authored direct plane layers for thermal vias."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_pcb_thermal_via_candidate_evidence import (
    pcb_thermal_via_coverage_candidates,
)
from kicad_tooling.hwrepo.pcb_thermal_via_coverage import pcb_thermal_via_coverage
from tests.pcb_thermal_via_support import (
    NETLIST_SHA256,
    netlist,
    requirement,
    snapshot,
    source_evidence,
    thermal_map,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.thermal_via_coverage"),
]


def _coverage(authored, observed):
    return pcb_thermal_via_coverage(
        authored,
        evidence=source_evidence(observed),
        netlist_sha256=NETLIST_SHA256,
        netlist=netlist(),
        mode="review",
    )


def test_thermal_via_direct_plane_requires_matching_filled_island_on_each_layer() -> None:
    from kicad_tooling.hwrepo.pcb_connectivity_observations import (
        PcbZoneFilledIslandObservation,
        PcbZoneIslandIdentity,
        PcbZoneObservation,
    )

    observed = snapshot()
    zone_id = "12345678-1234-5678-1234-567812345678"
    zone = PcbZoneObservation(
        uuid=zone_id,
        layer="B.Cu",
        name="Synthetic plane",
        net="PGND",
        filled_island_count=1,
        unanchored_pad_island_indexes=(),
        filled_islands=(
            PcbZoneFilledIslandObservation(
                island_index=0, outline_nm=((0, 0), (1000, 0), (0, 1000))
            ),
        ),
    )
    island = PcbZoneIslandIdentity(uuid=zone_id, layer="B.Cu", island_index=0)
    from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbZoneIdentity

    pad = observed.pads[0].model_copy(
        update={
            "connected_zones": (PcbZoneIdentity(uuid=zone_id, layer="B.Cu"),),
            "connected_islands": (island,),
        }
    )
    observed = type(observed).model_validate(
        {
            **observed.model_dump(),
            "pads": (pad,),
            "zones": (zone,),
        }
    )
    req = requirement().model_copy(update={"required_direct_plane_layers": ("B.Cu",)})
    control = _coverage(thermal_map(req), observed)
    assert control.status == "COMPLETE"
    assert control.entries[0].direct_plane_islands == (island,)
    fault = req.model_copy(update={"required_direct_plane_layers": ("F.Cu", "B.Cu")})
    report = _coverage(thermal_map(fault), observed)
    assert report.status == "INCOMPLETE"
    (finding,) = pcb_thermal_via_coverage_candidates(report)
    assert finding.evidence["required_direct_plane_layers"] == ("F.Cu", "B.Cu")
    with pytest.raises(ValidationError, match="belong to the copper stack"):
        type(req).model_validate({**req.model_dump(), "required_direct_plane_layers": ("In1.Cu",)})
