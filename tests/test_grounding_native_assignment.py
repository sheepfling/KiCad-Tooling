"""Ground domains require unambiguous native pin assignments."""

import pytest

from kicad_tooling.hwrepo.electrical import grounding_checks
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from tests.test_electrical_return_contracts import isolated_ground_inputs

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


@pytest.mark.parametrize(
    "case", ("control", "repeated", "spelling", "no-connect", "open", "net-name")
)
def test_ground_domain_requires_reliable_assignments(case: str) -> None:
    spec, observed = isolated_ground_inputs()
    updates: dict[str, object] = {}
    if case == "repeated":
        updates["nets"] = {**observed.nets, "GND": ("U1.2", "J1.2", "J1.2")}
    elif case == "spelling":
        updates["pin_functions"] = {"j1.2": "GND"}
    elif case == "no-connect":
        updates["pin_electrical_types"] = {"J1.2": "no_connect"}
    elif case == "open":
        updates["unconnected_nets"] = {"open": ("J1.2",)}
    elif case == "net-name":
        updates["nets"] = {**observed.nets, "gnd": ("U3.1",)}
    checks = {
        check.id: check for check in grounding_checks(spec, observed.model_copy(update=updates))
    }
    assert checks["grounding/GND"].status == ("PASS" if case == "control" else "FAIL")
    assert checks["grounding/AGND"].status == "PASS"


@pytest.mark.parametrize("exception", (False, True))
def test_ground_contract_rejects_case_colliding_net_names(exception: bool) -> None:
    domains = (GroundDomain(net="GND", pins=("J1.2",)),)
    with pytest.raises(ValueError, match="unique|both"):
        GroundingAnalysis(
            basis="Synthetic",
            domains=domains if exception else (*domains, GroundDomain(net="gnd", pins=("U1.2",))),
            reviewed_return_exceptions={"gnd": "Synthetic exception"} if exception else {},
        )
