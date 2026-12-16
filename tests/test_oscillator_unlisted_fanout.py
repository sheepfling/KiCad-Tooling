"""Opt-in review of oscillator path fanout."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.oscillator_output_paths import oscillator_output_path_mismatches
from tests.test_oscillator_output_paths import oscillator_output_netlist, oscillator_output_path_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.output_load_path_mismatch"),
]


@pytest.mark.parametrize("case", ("unlisted", "allowed", "dnp", "unrelated", "disabled"))
def test_unlisted_clock_fanout_is_opt_in(case: str) -> None:
    mapping = oscillator_output_path_map()
    (path,) = mapping.paths
    path = path.model_copy(
        update={
            "review_unlisted_net_pins": case != "disabled",
            "additional_net_pins": ("U4.1",) if case == "allowed" else (),
        }
    )
    mapping = mapping.model_copy(update={"paths": (path,)})
    observed = oscillator_output_netlist()
    nets = dict(observed.nets)
    net = "AUX" if case == "unrelated" else "CLK_LOAD"
    nets[net] = (*nets.get(net, ()), "U4.1")
    observed = observed.model_copy(
        update={
            "nets": nets,
            "components": {
                **observed.components,
                "U4": ComponentContract(value="Synthetic load", footprint="Synthetic:SOIC8"),
            },
            "dnp_components": ("U4",) if case == "dnp" else (),
        }
    )
    mismatches = oscillator_output_path_mismatches(mapping, observed)
    assert bool(mismatches) == (case == "unlisted")
    if mismatches:
        assert mismatches[0].issues == ("unlisted fitted path pin U4.1 on CLK_LOAD",)


def test_additional_clock_pins_must_be_unique_and_enabled() -> None:
    (path,) = oscillator_output_path_map().paths
    data = path.model_dump()
    for pins, enabled in ((("X1.1",), True), (("U4.1", "u4.1"), True), (("U4.1",), False)):
        with pytest.raises(ValidationError):
            type(path).model_validate(
                {**data, "additional_net_pins": pins, "review_unlisted_net_pins": enabled}
            )
