"""Grounding regressions for connected pins with missing native role labels."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisPending
from kicad_tooling.hwrepo.electrical import grounding_checks
from kicad_tooling.hwrepo.grounding_models import GroundDomain, GroundingAnalysis
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.return_path_lint]


def test_connected_pin_without_function_on_return_bearing_component_needs_review() -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic connector", footprint="")},
        nets={"RETURN_A": ("J1.7",), "SERIAL_RX": ("J1.9",)},
        component_pin_numbers={"J1": ("7", "9", "10")},
        pin_functions={"J1.7": "GND"},
    )
    requirement = GroundingAnalysis(
        basis="Synthetic connector return and connected contact review",
        domains=(GroundDomain(net="RETURN_A", pins=("J1.7",)),),
    )

    checks = {row.id: row for row in grounding_checks(requirement, observed)}
    role_evidence = checks["grounding/return-component-pin-role-evidence"]

    assert role_evidence.status == "FAIL"
    assert "J1.9 (native function missing; net(s)=SERIAL_RX)" in role_evidence.detail
    assert "J1.10" not in role_evidence.detail

    pending = grounding_checks(
        AnalysisPending(mode="pending", reason="Ground intent is not authored"), observed
    )
    assert "J1.9 (native function missing; net(s)=SERIAL_RX)" in pending[0].detail

    reviewed = requirement.model_copy(
        update={
            "reviewed_unclassified_pins": {
                "J1.9": "SERIAL_RX is a signal; the library omits its function label"
            }
        }
    )
    reviewed_check = {row.id: row for row in grounding_checks(reviewed, observed)}[
        "grounding/return-component-pin-role-evidence"
    ]
    assert reviewed_check.status == "PASS"

    stale_observed = observed.model_copy(
        update={"pin_functions": {"J1.7": "GND", "J1.9": "UART_RX"}}
    )
    stale_check = {row.id: row for row in grounding_checks(reviewed, stale_observed)}[
        "grounding/return-component-pin-role-evidence"
    ]
    assert stale_check.status == "FAIL"
    assert "stale unclassified-pin reviews" in stale_check.detail


def test_role_evidence_does_not_guess_returns_or_review_unconnected_pins() -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic connector", footprint="")},
        nets={"SERIAL_RX": ("J1.9",)},
        component_pin_numbers={"J1": ("7", "9", "10")},
    )
    requirement = GroundingAnalysis(
        basis="No native return role exists on this synthetic connector",
        domains=(GroundDomain(net="SERIAL_RX", pins=("J1.9",)),),
    )

    checks = {row.id: row for row in grounding_checks(requirement, observed)}
    role_evidence = checks["grounding/return-component-pin-role-evidence"]

    assert role_evidence.status == "PASS"
    assert "0 connected unclassified pin(s)" in role_evidence.detail


def test_unclassified_pin_exceptions_cannot_overlap_ground_domains_or_return_exceptions() -> None:
    with pytest.raises(
        ValueError, match="ground-domain pin cannot also have an unclassified-role exception"
    ):
        GroundingAnalysis(
            basis="Conflicting synthetic pin dispositions",
            domains=(GroundDomain(net="RETURN_A", pins=("J1.7",)),),
            reviewed_unclassified_pins={"J1.7": "Conflicting role disposition"},
        )
    with pytest.raises(ValueError, match="both return and unclassified-role exceptions"):
        GroundingAnalysis(
            basis="Conflicting synthetic pin dispositions",
            domains=(GroundDomain(net="RETURN_A", pins=("J1.8",)),),
            reviewed_return_pin_exceptions={"J1.7": "Isolated return"},
            reviewed_unclassified_pins={"j1.7": "Role metadata omitted"},
        )
