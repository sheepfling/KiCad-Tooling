"""Coincident physical pads cannot establish single-center geometry."""

import pytest

from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from kicad_tooling.hwrepo.pcb_switching_loop_geometry import loop_area_twice_nm2
from kicad_tooling.hwrepo.pcb_switching_loop_route_topology import mapped_endpoint_issue
from tests.design_lint_fixtures.pcb_switching_loop import requirement as loop_requirement
from tests.design_lint_fixtures.pcb_switching_loop import routed_mapping, routed_snapshot
from tests.design_lint_fixtures.pcb_switching_loop import snapshot as loop_snapshot
from tests.pcb_decoupling_support import mapping, requirement, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize("count", (None, 2))
def test_single_center_decoupling_requires_one_physical_pad(count: int | None) -> None:
    observed = snapshot()
    observed = observed.model_copy(
        update={
            "pads": tuple(
                p.model_copy(update={"physical_count": count}) if p.pad == "C1.2" else p
                for p in observed.pads
            )
        }
    )
    req = requirement().model_copy(update={"pad_distance_mode": "single"})
    entry = pcb_decoupling_entries(mapping(req), observed)[0]
    assert entry.status == "INCOMPLETE"
    assert any("physical count" in issue for issue in entry.candidates[0].issues)


@pytest.mark.parametrize("count", (None, 2))
def test_loop_area_requires_one_physical_pad(count: int | None) -> None:
    observed = loop_snapshot()
    pads = {
        p.pad.casefold(): p.model_copy(update={"physical_count": count}) if p.pad == "U1.1" else p
        for p in observed.pads
    }
    area, issues = loop_area_twice_nm2(loop_requirement(), pads)
    assert area is None
    assert any("physical count" in issue for issue in issues)


@pytest.mark.parametrize("count", (None, 2))
def test_loop_route_requires_one_physical_pad(count: int | None) -> None:
    observed = routed_snapshot()
    spec = routed_mapping().requirements[0]
    pads = {
        p.pad.casefold(): p.model_copy(update={"physical_count": count}) if p.pad == "U1.1" else p
        for p in observed.pads
    }
    issue = mapped_endpoint_issue(spec.route_edges[0], spec, pads)
    assert issue is not None and "physical" in issue
