"""Source-bound review prompts for footprint-only connector power pins."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from kicad_tooling.hwrepo.connector_coverage_models import ConnectorInterfaceReview
from kicad_tooling.hwrepo.connector_return_pins import (
    unconnected_generic_power_input_connector_pins,
)
from kicad_tooling.hwrepo.design_lint_connector_pin_candidates import connector_pin_candidates
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures.footprint_only_connector_pins import footprint_only_power_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]

_RULE_ID: DesignLintRuleId = "connector.footprint_only_unconnected_power_input"
_NETLIST_SHA256 = "a" * 64


def _observed(
    *,
    connected_pins: tuple[str, ...] = (),
    a7_footprint: str = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",
    include_native_connector: bool = True,
) -> NetlistContract:
    return footprint_only_power_netlist(
        electrical_type="power_in",
        connected_pins=connected_pins,
        a7_footprint=a7_footprint,
        include_native_connector=include_native_connector,
    )


def _lint(observed: NetlistContract, *, review: ConnectorInterfaceReview | None = None):
    coverage = evaluate_connector_coverage(
        observed,
        (),
        () if review is None else (review,),
        netlist_sha256=_NETLIST_SHA256,
    )
    findings = connector_pin_candidates(
        observed,
        connector_coverage=coverage,
        netlist_sha256=_NETLIST_SHA256,
    )
    return coverage, findings


def test_open_footprint_only_power_input_is_localized_with_exact_native_identity() -> None:
    observed = _observed(connected_pins=("A8.1", "B4.1"))

    coverage, findings = _lint(observed)

    candidates = tuple(item for item in findings if item.rule_id == _RULE_ID)
    assert coverage.netlist_sha256 == _NETLIST_SHA256
    assert tuple(item.subject.split(":", 1)[0] for item in candidates) == ("A7.1",)
    assert candidates[0].evidence == {
        "A7.1": (),
        "symbol": ("Vendor:CustomPort",),
        "pin_electrical_type": ("power_in",),
        "native_pin_function": ("1",),
        "candidate_footprint": ("Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical",),
        "connector_coverage_status": ("UNDECLARED",),
    }
    assert "connector.unconnected_power_input" in {item.rule_id for item in findings}
    assert "A7.1" not in {
        item.pin for item in unconnected_generic_power_input_connector_pins(observed)
    }
    assert any(
        item.rule_id == "connector.unconnected_power_input" and item.subject.startswith("J1.1:")
        for item in findings
    )
    assert not any(
        item.rule_id == _RULE_ID and item.subject.startswith("J1.1:") for item in findings
    )


def test_connected_power_input_and_project_not_applicable_review_are_controls() -> None:
    connected, connected_findings = _lint(_observed(connected_pins=("A7.1", "A8.1")))
    not_applicable, n_a_findings = _lint(
        _observed(connected_pins=("A8.1",)),
        review=ConnectorInterfaceReview(
            reference="A7",
            disposition="not_applicable",
            basis="Synthetic fixture connector footprint is intentionally not an interface",
        ),
    )

    assert connected.status == "UNDECLARED"
    assert not any(item.rule_id == _RULE_ID for item in connected_findings)
    assert next(entry for entry in not_applicable.entries if entry.reference == "A7").status == (
        "NOT_APPLICABLE"
    )
    assert not any(item.rule_id == _RULE_ID for item in n_a_findings)


@pytest.mark.parametrize(
    "footprint",
    (
        "Connector_TestPoint:TestPoint_Pad_D1.0mm",
        "Device:R_0603",
    ),
)
def test_testpoint_alias_and_ordinary_footprints_do_not_open_the_candidate_scope(
    footprint: str,
) -> None:
    coverage, findings = _lint(_observed(connected_pins=("A8.1",), a7_footprint=footprint))

    assert not any(entry.reference == "A7" for entry in coverage.entries)
    assert not any(item.rule_id == _RULE_ID for item in findings)


def test_stale_or_missing_netlist_identity_cannot_expand_connector_identity() -> None:
    observed = _observed()
    coverage = evaluate_connector_coverage(
        observed,
        (),
        (),
        netlist_sha256=_NETLIST_SHA256,
    )

    stale = connector_pin_candidates(
        observed,
        connector_coverage=coverage,
        netlist_sha256="b" * 64,
    )
    unbound = connector_pin_candidates(observed, connector_coverage=coverage)

    assert not any(item.rule_id == _RULE_ID for item in stale)
    assert not any(item.rule_id == _RULE_ID for item in unbound)


def test_footprint_only_power_input_findings_are_order_stable() -> None:
    observed = _observed(connected_pins=("A8.1", "B4.1"))
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )

    _, findings = _lint(observed)
    _, reordered_findings = _lint(reordered)

    assert findings == reordered_findings
