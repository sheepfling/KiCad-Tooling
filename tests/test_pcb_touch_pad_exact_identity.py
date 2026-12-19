"""Touch-pad evidence must refer to the exact native pad number."""

import pytest

from kicad_tooling.hwrepo.pcb_touch_pad_clearance import touch_pad_clearance_entries
from kicad_tooling.hwrepo.pcb_touch_pad_clearance_models import PcbTouchPadClearanceMap
from tests.pcb_touch_pad_clearance_support import clearance_map, netlist, requirement, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def test_touch_pad_observation_cannot_substitute_case_distinct_pad() -> None:
    source = snapshot()
    observation = source.touch_pad_clearance_observations[0].model_copy(update={"pad": "J1.a"})
    source = source.model_copy(update={"touch_pad_clearance_observations": (observation,)})
    (entry,) = touch_pad_clearance_entries(clearance_map(), source, netlist())
    assert entry.status == "INCOMPLETE"
    assert any("does not match" in issue for issue in entry.issues)


def test_touch_pad_map_distinguishes_native_pad_numbers() -> None:
    first = requirement(pad="J1.A")
    second = requirement(pad="J1.a", requirement_id="second")
    authored = PcbTouchPadClearanceMap(
        basis="Synthetic separate pads", requirements=(first, second)
    )
    assert len(authored.requirements) == 2
