"""Review unparsed and zero-ohm branches across mapped RC nodes."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize("case", ("unknown", "zero", "dnp", "unrelated"))
def test_rc_extra_resistor_branches_remain_visible(case: str) -> None:
    observed = rc_filter_netlist(fault="extra-parallel-resistor")
    components = dict(observed.components)
    components["R2"] = ComponentContract(
        value="0R" if case == "zero" else "unknown", footprint="Synthetic:0603"
    )
    nets = dict(observed.nets)
    if case == "unrelated":
        nets["GND"] = tuple(pin for pin in nets["GND"] if pin != "R2.2")
        nets["AUX"] = ("R2.2",)
    observed = observed.model_copy(
        update={
            "components": components,
            "nets": nets,
            "dnp_components": ("R2",) if case == "dnp" else (),
        }
    )
    (entry,) = scan_rc_filter_map(rc_filter_map(), observed, "a" * 64).entries
    assert entry.status == ("INCOMPLETE" if case in ("unknown", "zero") else "COMPLETE")
    assert entry.unlisted_parallel_components == (("R2",) if case in ("unknown", "zero") else ())
