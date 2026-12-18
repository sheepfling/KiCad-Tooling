"""Synthetic mapped connector supply/return contacts without a board endpoint."""

import pytest

from kicad_tooling.hwrepo.connector_board_side_contacts import connector_board_side_candidates
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract
from tests.design_lint_fixtures.connector_return_distribution import (
    connector_coverage,
    observed_link,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.design_lint_rule(rule_id="connector.board_side_endpoint_missing"),
]


def _source(*, board: bool = False, dnp: bool = False, power_symbol: bool = False, net="VCC"):
    roles = ("signal", "supply", "return")
    observed = observed_link(roles)
    nets = {"SIGNAL": ("J1.1",), net: ("J1.2",), "GND": ("J1.3",)}
    symbols = dict(observed.component_symbols)
    inventory = dict(observed.component_pin_numbers)
    if board or dnp or power_symbol:
        nets[net] = ("J1.2", "U1.1")
        symbols["U1"] = "power:VCC" if power_symbol else "Synthetic:Load"
        inventory["U1"] = ("1",)
    observed = observed.model_copy(
        update={
            "components": {"U1": ComponentContract(value="Load", footprint="Synthetic:Load")}
            if board or dnp or power_symbol
            else {},
            "nets": nets,
            "component_symbols": symbols,
            "component_pin_numbers": inventory,
            "dnp_components": ("U1",) if dnp else (),
        }
    )
    return observed, connector_coverage(roles, observed=observed)


def _findings(**kwargs):
    observed, coverage = _source(**kwargs)
    return connector_board_side_candidates(observed, coverage)


def test_connector_only_net_requests_review() -> None:
    found = _findings()
    assert {item.evidence["contact"] for item in found} == {("J1.2",), ("J1.3",)}
    observed, coverage = _source()
    result = evaluate(
        "synthetic",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic",
            observed=observed,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(),
        connector_coverage=coverage,
    )
    assert result.status == "REVIEW"
    assert any(item.rule_id == "connector.board_side_endpoint_missing" for item in result.findings)


def test_fitted_board_endpoint_clears_review() -> None:
    assert tuple(item.evidence["contact"] for item in _findings(board=True)) == (("J1.3",),)


@pytest.mark.parametrize("variant", ("dnp", "power_symbol"))
def test_nonphysical_peers_do_not_clear_review(variant: str) -> None:
    found = _findings(**{variant: True})
    assert ("J1.2",) in {item.evidence["contact"] for item in found}


def test_order_and_net_names_do_not_change_detection() -> None:
    observed, coverage = _source(net="RAIL")
    reverse = observed.model_copy(update={"nets": dict(reversed(tuple(observed.nets.items())))})
    original = connector_board_side_candidates(observed, coverage)
    reordered = connector_board_side_candidates(reverse, coverage)
    assert original == reordered
    assert {item.evidence["contact"] for item in original} == {
        item.evidence["contact"] for item in _findings()
    }


def test_unknown_peer_and_stale_mapping_do_not_infer_missing_endpoint() -> None:
    observed, coverage = _source(board=True)
    unknown = observed.model_copy(
        update={
            "component_symbols": {"J1": observed.component_symbols["J1"]},
        }
    )
    assert ("J1.2",) not in {
        item.evidence["contact"] for item in connector_board_side_candidates(unknown, coverage)
    }
    stale = observed.model_copy(update={"nets": {"OTHER": ("J1.2",)}})
    assert connector_board_side_candidates(stale, coverage) == ()


def test_candidate_fields_cannot_disagree_with_native_source() -> None:
    from dataclasses import replace

    observed, coverage = _source()
    candidate = connector_board_side_candidates(observed, coverage)[0]
    with pytest.raises(ValueError, match="must match source evidence"):
        replace(candidate, evidence={"contact": ("J99.1",)})


def test_source_evidence_rejects_a_now_connected_contact() -> None:
    from kicad_tooling.hwrepo.connector_board_side_contacts import ConnectorBoardSideEvidence

    observed, coverage = _source()
    candidate = connector_board_side_candidates(observed, coverage)[0]
    connected, connected_coverage = _source(board=True)
    assert candidate.source_evidence.contact.component_pin == "J1.2"
    with pytest.raises(ValueError, match="must match the current source"):
        ConnectorBoardSideEvidence(connected, connected_coverage, candidate.source_evidence.contact)


@pytest.mark.parametrize("fault", ["open", "multiple"])
def test_uncertain_board_endpoint_cannot_establish_missing_or_present_endpoint(fault: str) -> None:
    observed, coverage = _source(board=True)
    update = (
        {"unconnected_nets": {"open": ("U1.1",)}}
        if fault == "open"
        else {"nets": {**observed.nets, "OTHER": ("U1.1",)}}
    )
    uncertain = observed.model_copy(update=update)
    contacts = {
        item.evidence["contact"] for item in connector_board_side_candidates(uncertain, coverage)
    }
    assert ("J1.2",) not in contacts
    assert ("J1.3",) in contacts


def test_ambiguous_peer_cannot_create_a_missing_endpoint_prompt() -> None:
    observed, coverage = _source(board=True, dnp=True)
    uncertain = observed.model_copy(
        update={"dnp_components": (), "unconnected_nets": {"open": ("U1.1",)}}
    )
    assert ("J1.2",) not in {
        item.evidence["contact"] for item in connector_board_side_candidates(uncertain, coverage)
    }


@pytest.mark.parametrize("missing", ("component", "symbol_collision", "inventory_collision"))
def test_incomplete_peer_identity_cannot_clear_board_side_review(missing: str) -> None:
    observed, coverage = _source(board=True)
    if missing == "component":
        update = {"components": {k: v for k, v in observed.components.items() if k != "U1"}}
    elif missing == "symbol_collision":
        update = {"component_symbols": {**observed.component_symbols, "u1": "Synthetic:Other"}}
    else:
        update = {"component_pin_numbers": {**observed.component_pin_numbers, "u1": ("2",)}}
    uncertain = observed.model_copy(update=update)
    contacts = {
        item.evidence["contact"] for item in connector_board_side_candidates(uncertain, coverage)
    }
    assert ("J1.2",) not in contacts
    assert ("J1.3",) in contacts


@pytest.mark.parametrize(
    "collision", ("duplicate_assignment", "pin_spelling", "component_spelling")
)
def test_conflicting_peer_identity_remains_uncertain(collision: str) -> None:
    observed, coverage = _source(board=True)
    if collision == "duplicate_assignment":
        update = {"nets": {**observed.nets, "VCC": ("J1.2", "U1.1", "U1.1")}}
    elif collision == "pin_spelling":
        update = {"pin_functions": {**observed.pin_functions, "u1.1": "VIN"}}
    else:
        update = {"components": {**observed.components, "u1": observed.components["U1"]}}
    uncertain = observed.model_copy(update=update)
    contacts = {
        item.evidence["contact"] for item in connector_board_side_candidates(uncertain, coverage)
    }
    assert ("J1.2",) not in contacts
    assert ("J1.3",) in contacts


@pytest.mark.parametrize("field", ("components", "component_symbols", "component_pin_numbers"))
def test_mismatched_peer_reference_spellings_cannot_clear_review(field: str) -> None:
    observed, coverage = _source(board=True)
    mapping = dict(getattr(observed, field))
    mapping["u1"] = mapping.pop("U1")
    uncertain = observed.model_copy(update={field: mapping})
    contacts = {
        item.evidence["contact"] for item in connector_board_side_candidates(uncertain, coverage)
    }
    assert ("J1.2",) not in contacts
    assert ("J1.3",) in contacts
