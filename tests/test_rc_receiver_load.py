"""Bind reviewed RC termination assumptions to native receiver evidence."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from kicad_tooling.hwrepo.rc_receiver_load import RcReceiverLoad
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


def _load() -> RcReceiverLoad:
    return RcReceiverLoad(
        reference="U1",
        pin="U1.1",
        expected_symbol="Synthetic:Receiver",
        expected_footprint="Synthetic:SOIC",
        expected_pin_function="IN",
        basis="Synthetic receiver impedance",
    )


@pytest.mark.parametrize("case", ("control", "wrong-net", "dnp", "function", "open", "identity"))
def test_receiver_load_requires_exact_native_evidence(case: str) -> None:
    observed = rc_filter_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "U1": ComponentContract(value="Synthetic", footprint="Synthetic:SOIC"),
            },
            "component_symbols": {**observed.component_symbols, "U1": "Synthetic:Receiver"},
            "component_pin_numbers": {**observed.component_pin_numbers, "U1": ("1",)},
            "pin_functions": {**observed.pin_functions, "U1.1": "IN"},
            "pin_electrical_types": {**observed.pin_electrical_types, "U1.1": "input"},
            "nets": {
                **observed.nets,
                "FILTER_OUT" if case != "wrong-net" else "OTHER": (
                    *observed.nets.get("FILTER_OUT" if case != "wrong-net" else "OTHER", ()),
                    "U1.1",
                ),
            },
            "dnp_components": ("U1",) if case == "dnp" else (),
            "unconnected_nets": {"open": ("U1.1",)} if case == "open" else {},
        }
    )
    load = _load()
    if case == "function":
        load = load.model_copy(update={"expected_pin_function": "OTHER"})
    if case == "identity":
        load = load.model_copy(update={"expected_symbol": "Synthetic:Other"})
    mapping = rc_filter_map()
    item = mapping.filters[0].model_copy(
        update={
            "receiver_load": load,
            "terminations": RcFilterTerminations(
                source_minimum_ohms=0,
                source_maximum_ohms=0,
                load_minimum_ohms=1e9,
                load_maximum_ohms=1e9,
                basis="Synthetic load",
            ),
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerances",
        }
    )
    (entry,) = scan_rc_filter_map(
        mapping.model_copy(update={"filters": (item,)}), observed, "a" * 64
    ).entries
    assert entry.status == ("COMPLETE" if case == "control" else "INCOMPLETE")
    assert entry.receiver_load == load
    if case != "control":
        assert entry.loaded_corner_minimum_hz is None
        assert any("U1" in issue for issue in entry.issues)


def test_receiver_load_requires_matching_pin_and_terminations() -> None:
    with pytest.raises(ValidationError, match="belong"):
        RcReceiverLoad.model_validate({**_load().model_dump(), "pin": "U2.1"})
    item = rc_filter_map().filters[0]
    with pytest.raises(ValidationError, match="requires terminations"):
        type(item).model_validate({**item.model_dump(), "receiver_load": _load()})
