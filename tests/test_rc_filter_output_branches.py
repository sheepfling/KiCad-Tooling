"""Unmodeled passive paths from the RC output invalidate the simple model."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize("kind", ("R", "C"))
@pytest.mark.parametrize("case", ("connected", "dnp", "unrelated", "open"))
def test_output_branch_to_external_net(kind: str, case: str) -> None:
    observed = rc_filter_netlist()
    reference = f"{kind}2"
    components = {
        **observed.components,
        reference: ComponentContract(
            value="10k" if kind == "R" else "10nF", footprint="Synthetic:0603"
        ),
    }
    symbols = {**observed.component_symbols, reference: f"Device:{kind}"}
    inventories = {**observed.component_pin_numbers, reference: ("1", "2")}
    nets = dict(observed.nets)
    first_net = "AUX" if case == "unrelated" else "FILTER_OUT"
    if case != "open":
        nets[first_net] = (*nets.get(first_net, ()), f"{reference}.1")
    nets["OTHER"] = (f"{reference}.2",)
    observed = observed.model_copy(
        update={
            "components": components,
            "component_symbols": symbols,
            "component_pin_numbers": inventories,
            "nets": nets,
            "dnp_components": (reference,) if case == "dnp" else (),
        }
    )
    (entry,) = scan_rc_filter_map(rc_filter_map(), observed, "a" * 64).entries
    assert entry.status == ("INCOMPLETE" if case == "connected" else "COMPLETE")
    assert entry.unlisted_parallel_components == ((reference,) if case == "connected" else ())
