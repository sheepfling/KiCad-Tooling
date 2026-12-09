"""USB D+/D- series-path symmetry remains a configurable review heuristic."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import candidates, evaluate
from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.usb_series_path_balance import usb_series_path_balance_netlist
from tests.usb_peer_reference_support import PATH_RULE_ID, usb_series_data_map

RULE_ID = "bus.usb_data_pair_series_path_asymmetry"

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]


def _report(
    observed: NetlistContract,
    *,
    path_map=None,
    override: DesignLintRuleOverride | None = None,
    ignore: DesignLintIgnore | None = None,
):
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-usb-series-balance",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    return evaluate(
        "synthetic-usb-series-balance",
        coach,
        DesignLintPolicy(
            usb_data_path_map=path_map,
            rules=() if override is None else (override,),
            ignores=() if ignore is None else (ignore,),
        ),
    )


def _rule_candidates(
    observed: NetlistContract,
    *,
    path_map=None,
):
    return tuple(
        item for item in candidates(observed, usb_data_path_map=path_map) if item.rule_id == RULE_ID
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_one_sided_series_resistor_requests_exact_path_review() -> None:
    report = _report(
        usb_series_path_balance_netlist(positive_resistor="27R", negative_resistor=None)
    )

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert report.status == "REVIEW"
    assert finding.mode == "review"
    assert finding.subject == "J1 / U1: USB 2.0 D+/D- series paths differ"
    assert finding.evidence["asymmetry_kind"] == ("series_topology",)
    assert finding.evidence["USB_D+_path"] == (
        "D+: J1.1 / U1.1=USB_DP to USB_DP_PHY through R1 (Device:R, 27R)",
    )
    assert finding.evidence["USB_D-_path"] == ("D-: direct J1.2 / U1.2=USB_DM",)
    coverage = report.usb_peer_reference_coverage
    assert coverage is not None and coverage.netlist_sha256 == "a" * 64


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("positive", "negative"),
    (
        pytest.param(None, None, id="both-direct"),
        pytest.param("27R", "27R", id="equal-resistors"),
        pytest.param("27R", "0.027k", id="equivalent-values"),
        pytest.param("value-unknown", "another-unknown", id="unparseable-values"),
    ),
)
def test_symmetric_or_unmeasurable_paths_are_quiet(
    positive: str | None,
    negative: str | None,
) -> None:
    observed = usb_series_path_balance_netlist(
        positive_resistor=positive,
        negative_resistor=negative,
    )

    assert _rule_candidates(observed) == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_different_parseable_resistor_values_request_review() -> None:
    observed = usb_series_path_balance_netlist(
        positive_resistor="27R",
        negative_resistor="33R",
    )

    finding = next(item for item in _report(observed).findings if item.rule_id == RULE_ID)
    assert finding.evidence["asymmetry_kind"] == ("nominal_resistance",)
    assert "different parseable nominal series-resistor values" in finding.message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_authored_endpoint_map_owns_path_and_stale_map_keeps_exact_mismatch() -> None:
    observed = usb_series_path_balance_netlist(
        positive_resistor="27R",
        negative_resistor=None,
    )

    report = _report(observed, path_map=usb_series_data_map())
    assert RULE_ID not in {item.rule_id for item in report.findings}
    assert PATH_RULE_ID in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_override_ignore_input_order_and_repair_are_deterministic() -> None:
    fault = usb_series_path_balance_netlist(
        positive_resistor="27R",
        negative_resistor=None,
    )
    candidate = _rule_candidates(fault)[0]
    ignored = _report(
        fault,
        ignore=DesignLintIgnore(
            rule_id=RULE_ID,
            fingerprint=fingerprint(candidate),
            reason="Synthetic exact-ignore lifecycle regression",
        ),
    )
    blocked = _report(
        fault,
        override=DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="block",
            reason="Synthetic policy regression",
        ),
    )
    reordered = fault.model_copy(update={"nets": dict(reversed(tuple(fault.nets.items())))})
    repaired = usb_series_path_balance_netlist(
        positive_resistor="27R",
        negative_resistor="27R",
    )

    ignored_finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert ignored_finding.disposition == "IGNORED"
    assert next(item for item in blocked.findings if item.rule_id == RULE_ID).mode == "block"
    assert _rule_candidates(reordered)[0].evidence == candidate.evidence
    assert _rule_candidates(repaired) == ()
