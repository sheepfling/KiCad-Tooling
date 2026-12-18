"""Unrefilled zones cannot establish mapped PCB decoupling connectivity."""

import pytest

from kicad_tooling.hwrepo.pcb_decoupling import pcb_decoupling_entries
from tests.pcb_decoupling_support import mapping, snapshot

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.decoupling_proximity"),
]


@pytest.mark.parametrize("refilled", (False, True))
def test_decoupling_requires_refilled_copper_evidence(refilled):
    observed = snapshot().model_copy(update={"zones_refilled": refilled})
    entry = pcb_decoupling_entries(mapping(), observed)[0]
    assert (entry.status == "COMPLETE") == refilled
    if not refilled:
        assert not entry.selected_capacitors
        assert any("not refilled" in issue for issue in entry.issues)
