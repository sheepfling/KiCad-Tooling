"""Review named, open connector pins with free or unspecified native types."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorCoverageReport,
    ConnectorInventoryReview,
)
from kicad_tooling.hwrepo.design_lint_connectors_unreviewed_open_untyped_contact import (
    RULE_ID,
    unreviewed_open_untyped_contact_candidates,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.connector_unreviewed_pinout import (
    unreviewed_connector_pinout_netlist,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]

NETLIST_SHA256 = "d" * 64
INVENTORY_BASIS = "Synthetic review covered the complete connector inventory"


def _coverage(observed: NetlistContract) -> ConnectorCoverageReport:
    return evaluate_connector_coverage(
        observed,
        (),
        (),
        inventory_review=ConnectorInventoryReview(basis=INVENTORY_BASIS),
    )


def _candidates(
    observed: NetlistContract,
    *,
    coverage: ConnectorCoverageReport | None = None,
    digest: str | None = NETLIST_SHA256,
):
    return unreviewed_open_untyped_contact_candidates(
        observed,
        _coverage(observed) if coverage is None else coverage,
        digest,
    )


@pytest.mark.parametrize("electrical_type", ("free", "unspecified"))
def test_named_open_untyped_contact_gets_source_bound_pinout_review(
    electrical_type: str,
) -> None:
    observed = unreviewed_connector_pinout_netlist(
        electrical_type=electrical_type,
        connected=False,
    )

    findings = _candidates(observed)

    assert [item.subject for item in findings] == [
        f"J1.1: open {electrical_type} connector contact is not in connector review"
    ]
    finding = findings[0]
    assert finding.rule_id == RULE_ID
    assert finding.evidence["component_pin"] == ("J1.1",)
    assert finding.evidence["native_electrical_type"] == (electrical_type,)
    assert finding.evidence["native_symbol_function"] == ("UART_TX",)
    assert finding.evidence["assigned_nets"] == ()
    assert finding.evidence["native_netlist_sha256"] == (NETLIST_SHA256,)
    assert "intentional-open reason" in finding.message
    assert "establish the contact role" in finding.message
    assert "PCB continuity" in finding.message


@pytest.mark.parametrize("electrical_type", ("free", "unspecified"))
def test_assigned_untyped_contact_is_a_control(electrical_type: str) -> None:
    observed = unreviewed_connector_pinout_netlist(
        electrical_type=electrical_type,
        connected=True,
    )

    assert _candidates(observed) == ()


@pytest.mark.parametrize(
    ("function", "electrical_type", "dnp"),
    (
        pytest.param("Pin_1", "free", False, id="generic-function"),
        pytest.param("2", "unspecified", False, id="numeric-function"),
        pytest.param("UART_TX", "passive", False, id="passive-owned-by-sibling-rule"),
        pytest.param("UART_TX", "input", False, id="assigned-active-owned-by-sibling-rule"),
        pytest.param("UART_TX", "power_in", False, id="power-input-owned-by-specific-rule"),
        pytest.param("UART_TX", "free", True, id="dnp-connector"),
        pytest.param("GND", "free", False, id="return-function-owned-by-specific-rule"),
        pytest.param("VBUS", "unspecified", False, id="supply-function-owned-by-specific-rule"),
    ),
)
def test_other_roles_and_native_types_are_controls(
    function: str,
    electrical_type: str,
    dnp: bool,
) -> None:
    observed = unreviewed_connector_pinout_netlist(
        function=function,
        electrical_type=electrical_type,
        connected=False,
        dnp=dnp,
    )

    assert _candidates(observed) == ()


def test_inventory_review_and_netlist_digest_are_required() -> None:
    observed = unreviewed_connector_pinout_netlist(
        electrical_type="free",
        connected=False,
    )
    uncovered = evaluate_connector_coverage(observed, (), ())

    assert _candidates(observed, coverage=uncovered) == ()
    assert _candidates(observed, digest=None) == ()


def test_stale_native_function_evidence_cannot_create_candidate() -> None:
    observed = unreviewed_connector_pinout_netlist(
        electrical_type="unspecified",
        connected=False,
    )
    coverage = _coverage(observed)
    stale = observed.model_copy(update={"pin_functions": {"J1.1": "UART_RX", "J1.2": "GND"}})

    assert _candidates(stale, coverage=coverage) == ()


def test_candidate_order_is_stable_under_native_mapping_reordering() -> None:
    forward = unreviewed_connector_pinout_netlist(
        electrical_type="free",
        connected=False,
    )
    reverse = forward.model_copy(
        update={
            "components": dict(reversed(tuple(forward.components.items()))),
            "nets": dict(reversed(tuple(forward.nets.items()))),
        }
    )

    assert _candidates(forward) == _candidates(reverse)
