"""Reviewed maximum external fitted-reference fanout controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.hwrepo.pin_relationship_checks import pin_relationship_checks

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    "maximum,case,status",
    (
        (1, "normal", "PASS"),
        (0, "normal", "FAIL"),
        (1, "extra", "FAIL"),
        (1, "dnp", "PASS"),
        (1, "unknown", "FAIL"),
        (1, "same-component", "PASS"),
    ),
)
def test_external_reference_ceiling(maximum: int, case: str, status: str) -> None:
    refs = ("J1", "U1", "U2")
    net = ("J1.1", "U1.1")
    if case == "extra" or case == "dnp":
        net += ("U2.1",)
    elif case == "unknown":
        net += ("X1.1",)
    elif case == "same-component":
        net += ("U1.2",)
    observed = NetlistContract(
        components={ref: ComponentContract(value="Synthetic", footprint="") for ref in refs},
        component_symbols={ref: "Synthetic:Part" for ref in refs},
        component_pin_numbers={"J1": ("1",), "U1": ("1", "2"), "U2": ("1",)},
        dnp_components=("U2",) if case == "dnp" else (),
        nets={"RAIL": net},
    )
    rule = PinRelationshipRule(
        id="fanout",
        basis="Synthetic",
        topology="assigned",
        pins=("J1.1",),
        maximum_external_references=maximum,
    )
    (check,) = pin_relationship_checks(
        PinConnectivityAnalysis(basis="Synthetic", rules=(rule,)), observed
    )
    assert check.status == status


def test_fanout_policy_rejects_impossible_minimum() -> None:
    with pytest.raises(ValidationError):
        PinRelationshipRule(
            id="fanout",
            basis="Synthetic",
            topology="assigned",
            pins=("J1.1",),
            minimum_peer_components=2,
            maximum_external_references=1,
        )
