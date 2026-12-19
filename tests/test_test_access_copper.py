"""Test-access copper requires a fitted, exact, physically connected target."""

from typing import Literal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical_test_access_contract_assignments import (
    test_access_authored_pin_net_assignments as assignments,
)
from kicad_tooling.hwrepo.pcb_test_access_models import TestAccessCopperTarget as CopperTarget
from kicad_tooling.hwrepo.test_access_copper import (
    test_access_copper_checks as copper_checks,
)
from kicad_tooling.hwrepo.test_access_copper import (
    test_access_copper_requested as copper_requested,
)
from tests.design_lint_fixtures.pcb_return_paths import pad
from tests.power_copper_snapshot_support import power_copper_snapshot
from tests.test_control_inputs import control_netlist
from tests.test_test_access import access_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]


def _spec():
    spec = access_requirement()
    decision = spec.decisions[0]
    assert decision.mode == "required"
    endpoint = decision.endpoints[0].model_copy(
        update={
            "copper_target": CopperTarget(
                pin="U1.1", symbol="Synthetic:Controller", footprint="Package_QFN:QFN-16"
            )
        }
    )
    from kicad_tooling.hwrepo.pcb_test_access_models import PcbAccessAnalysis

    return spec.model_copy(
        update={
            "decisions": (decision.model_copy(update={"endpoints": (endpoint,)}),),
            "pcb_accessibility": PcbAccessAnalysis(basis="Synthetic routed access"),
        }
    )


def _pads(fault: str):
    group = ("J1.9", "U1.1")
    first = pad(
        "J1.9",
        "RESET_N",
        footprint="Connector:Dsub-9_Male",
        connected=group if fault != "open" else None,
    )
    second = pad(
        "U1.1",
        "RESET_N",
        footprint="Package_QFN:QFN-16",
        connected=group if fault != "open" else None,
    )
    if fault == "dnp":
        second = second.model_copy(update={"dnp": True})
    elif fault == "footprint":
        second = second.model_copy(update={"footprint": "Wrong:Footprint"})
    elif fault == "stacked":
        second = second.model_copy(update={"physical_count": 2, "positions_nm": ((0, 0), (1, 0))})
    return first, second


@pytest.mark.parametrize(
    ("fault", "expected"),
    (
        ("none", "PASS"),
        ("open", "FAIL"),
        ("dnp", "FAIL"),
        ("footprint", "FAIL"),
        ("stacked", "NOT_RUN"),
    ),
)
def test_access_target_requires_verified_copper(fault: str, expected: str) -> None:
    spec = _spec()
    assert copper_requested(spec)
    assert {item.pin for item in assignments(spec)} == {"J1.9", "U1.1"}
    snapshot = power_copper_snapshot(_pads(fault))
    rows = copper_checks(spec, control_netlist(), snapshot, evidence_valid=True)
    assert rows[0].status == expected


def test_unbound_evidence_cannot_prove_access() -> None:
    assert (
        copper_checks(
            _spec(), control_netlist(), power_copper_snapshot(_pads("none")), evidence_valid=False
        )[0].status
        == "NOT_RUN"
    )


@pytest.mark.parametrize("fault", ("same", "malformed"))
def test_target_requires_distinct_exact_pin(fault: Literal["same", "malformed"]) -> None:
    spec = _spec()
    decision = spec.decisions[0]
    assert decision.mode == "required"
    endpoint = decision.endpoints[0]
    if fault == "same":
        with pytest.raises(ValidationError, match="must differ"):
            type(endpoint).model_validate(
                {
                    **endpoint.model_dump(),
                    "copper_target": {
                        "pin": "J1.9",
                        "symbol": "Synthetic:Symbol",
                        "footprint": "Synthetic:FP",
                    },
                }
            )
    else:
        with pytest.raises(ValidationError, match="exact reference.pin"):
            CopperTarget(pin="U1", symbol="Synthetic:Symbol", footprint="Synthetic:FP")


@pytest.mark.parametrize("fault", ("symbol", "ambiguous-symbol", "ambiguous-component"))
def test_target_identity_cannot_be_replaced_or_ambiguous(fault: str) -> None:
    observed = control_netlist()
    if fault == "symbol":
        observed = observed.model_copy(
            update={"component_symbols": {**observed.component_symbols, "U1": "Synthetic:Other"}}
        )
    elif fault == "ambiguous-symbol":
        observed = observed.model_copy(
            update={"component_symbols": {**observed.component_symbols, "u1": "Synthetic:Other"}}
        )
    else:
        observed = observed.model_copy(
            update={"components": {**observed.components, "u1": observed.components["U1"]}}
        )
    assert (
        copper_checks(_spec(), observed, power_copper_snapshot(_pads("none")), evidence_valid=True)[
            0
        ].status
        == "FAIL"
    )
