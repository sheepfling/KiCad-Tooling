"""Reviewed direct power pin signatures bind native function and type."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_connectivity import power_connectivity_checks
from kicad_tooling.hwrepo.power_connectivity_models import (
    PowerPinEndpointRequirement,
    PowerPinSignatureRequirement,
)
from tests.electrical_power_connectivity_support import (
    power_connectivity_netlist,
    power_connectivity_requirement,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("function", "electrical_type", "expected"),
    [
        ("1", "power_in", "PASS"),
        ("1", "POWER_IN", "PASS"),
        ("wrong", "power_in", "FAIL"),
        ("1", "output", "FAIL"),
        ("1", None, "PASS"),
    ],
)
def test_direct_power_signature(function: str, electrical_type: str | None, expected: str) -> None:
    spec = power_connectivity_requirement()
    rail = spec.rails[0]
    load = rail.loads[0]
    endpoint = load.endpoints[0]
    signed = endpoint.model_copy(
        update={
            "pin_signatures": (
                PowerPinSignatureRequirement(
                    pin="U40.1", function=function, electrical_type=electrical_type
                ),
            )
        }
    )
    updated = spec.model_copy(
        update={
            "rails": (
                rail.model_copy(
                    update={
                        "loads": (
                            load.model_copy(update={"endpoints": (signed, *load.endpoints[1:])}),
                        ),
                    }
                ),
            )
        }
    )
    observed = power_connectivity_netlist()
    observed = observed.model_copy(
        update={
            "pin_electrical_types": {
                **observed.pin_electrical_types,
                "U40.1": "power_in",
            }
        }
    )
    rows = power_connectivity_checks(updated, observed)
    assert rows[-1].status == expected


@pytest.mark.parametrize("pins", [("U40.2",), ("U40.1", "u40.1")])
def test_signatures_must_uniquely_name_declared_pins(pins: tuple[str, ...]) -> None:
    endpoint = power_connectivity_requirement().rails[0].loads[0].endpoints[0]
    with pytest.raises(ValidationError, match="uniquely name declared"):
        PowerPinEndpointRequirement.model_validate(
            {
                **endpoint.model_dump(),
                "pin_signatures": tuple({"pin": pin, "function": "1"} for pin in pins),
            }
        )


@pytest.mark.parametrize("conflict", [False, True])
def test_series_and_direct_signatures_agree(conflict: bool) -> None:
    from kicad_tooling.hwrepo.power_path_rail_identity import validate_power_path_rail_identities
    from tests.design_lint_fixtures.power_paths import power_path_map

    paths = power_path_map()
    path = paths.paths[0]
    start = path.start.model_copy(
        update={
            "part_id": "SYNTHETIC",
            "pin_function": "VIN",
            "pin_electrical_type": "passive",
        }
    )
    paths = paths.model_copy(update={"paths": (path.model_copy(update={"start": start}),)})
    rails = power_connectivity_requirement()
    rail = rails.rails[0]
    group = rail.source_groups[0]
    endpoint = group.endpoints[0].model_copy(
        update={
            "reference": "J1",
            "symbol": start.symbol,
            "footprint": start.footprint,
            "pins": ("J1.1",),
            "pin_signatures": (
                PowerPinSignatureRequirement(
                    pin="J1.1",
                    function="VOUT" if conflict else "VIN",
                ),
            ),
        }
    )
    group = group.model_copy(update={"endpoints": (endpoint,)})
    rails = rails.model_copy(
        update={"rails": (rail.model_copy(update={"source_groups": (group,)}),)}
    )
    if conflict:
        with pytest.raises(ValueError, match="conflict on J1.1 function"):
            validate_power_path_rail_identities(paths, rails)
    else:
        validate_power_path_rail_identities(paths, rails)


def test_native_function_comparison_is_case_sensitive() -> None:
    from kicad_tooling.hwrepo.power_pin_signatures import power_pin_signature_issues

    observed = power_connectivity_netlist().model_copy(update={"pin_functions": {"U40.1": "VIN"}})
    assert not power_pin_signature_issues(observed, "U40.1", "VIN", None)
    assert power_pin_signature_issues(observed, "U40.1", "vin", None)


@pytest.mark.parametrize("evidence", ["open", "repeated", "spelling"])
def test_unreliable_native_pin_cannot_satisfy_signature(evidence: str) -> None:
    from kicad_tooling.hwrepo.power_pin_signatures import power_pin_signature_issues

    observed = power_connectivity_netlist().model_copy(update={"pin_functions": {"U40.1": "VIN"}})
    if evidence == "open":
        observed = observed.model_copy(update={"unconnected_nets": {"open": ("U40.1",)}})
    elif evidence == "repeated":
        observed = observed.model_copy(update={"nets": {"A": ("U40.1",), "B": ("U40.1",)}})
    else:
        observed = observed.model_copy(update={"pin_electrical_types": {"u40.1": "power_in"}})
    reason = {
        "open": "explicitly unconnected",
        "repeated": "repeated net",
        "spelling": "conflicting pin spellings",
    }[evidence]
    assert reason in power_pin_signature_issues(observed, "U40.1", "VIN", None)[0]


def test_reused_signature_index_matches_single_check() -> None:
    from kicad_tooling.hwrepo.power_pin_signatures import (
        PowerPinSignatureIndex,
        power_pin_signature_issues,
    )

    observed = power_connectivity_netlist()
    index = PowerPinSignatureIndex(observed)
    for pin in ("U40.1", "J40.1", "X1.1"):
        for function in ("1", "missing", None):
            assert index.issues(pin, function, "POWER_IN") == power_pin_signature_issues(
                observed, pin, function, "POWER_IN"
            )
