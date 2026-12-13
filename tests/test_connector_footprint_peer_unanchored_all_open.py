"""Configurable heuristic tests for unanchored all-open connector aliases."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.connector_footprint_peer_pin_types import (
    ConnectorFootprintPeerPinScan,
)
from kicad_tooling.hwrepo.connector_footprint_peer_pins import (
    scan_connector_footprint_peer_pin_assignments,
)
from kicad_tooling.hwrepo.design_lint_connector_footprint_candidate_evidence import (
    ConnectorFootprintPeerPinCandidate,
)
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.connector_footprint_peer_support import lint_report, peer_netlist

RULE_ID = "connector.footprint_peer_pin_all_open_unanchored"
pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint]


def _unanchored_all_open_source() -> NetlistContract:
    return peer_netlist(assignments=(("PORT_A", "PORT_B"), (None, None)))


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_all_open_alias_is_opt_in_review() -> None:
    source = _unanchored_all_open_source()

    default = lint_report(source)
    candidate = next(item for item in default.findings if item.rule_id == RULE_ID)
    assert candidate.mode == "off"
    assert candidate.disposition == "RULE_OFF"
    assert candidate.evidence["assignments"] == (
        "J1.2=<unassigned>",
        "J2.2=<unassigned>",
    )
    assert candidate.evidence["common_anchor_pin_numbers"] == ()
    assert "no common assigned pin anchor" in candidate.message
    assert "do not establish" in candidate.message
    coverage = default.connector_peer_pin_coverage
    assert coverage is not None
    alias = coverage.footprint_alias_coverage
    assert alias.all_open_peer_pin_group_count == 1
    assert alias.unanchored_all_open_peer_pin_group_count == 1
    assert alias.all_open_finding_count == 0
    assert alias.unanchored_all_open_finding_count == 1

    review_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id=RULE_ID,
                mode="review",
                reason="Synthetic project opts into unanchored all-open review.",
            ),
        ),
    )
    review = lint_report(source, review_policy)
    assert review.status == "REVIEW"
    assert next(item for item in review.findings if item.rule_id == RULE_ID).disposition == "OPEN"

    blocked = lint_report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project exercises the explicit block override.",
                ),
            )
        ),
    )
    assert blocked.status == "FAIL"
    assert next(item for item in blocked.findings if item.rule_id == RULE_ID).mode == "block"

    ignored = lint_report(
        source,
        DesignLintPolicy(
            rules=review_policy.rules,
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=candidate.fingerprint,
                    reason="Synthetic project records an intentional open contact.",
                ),
            ),
        ),
    )
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_all_open_alias_skips_assigned_and_ineligible_controls() -> None:
    controls = (
        peer_netlist(assignments=(("PORT_A", "PORT_B"), ("DATA_A", "DATA_B"))),
        peer_netlist(assignments=(("GND", "GND"), (None, None))),
        peer_netlist(
            assignments=(("PORT_A", "PORT_B"), (None, None)),
            functions=("Pin_1", "UART_RX"),
        ),
        peer_netlist(
            assignments=(("PORT_A", "PORT_B"), (None, None)),
            electrical_types=("passive", "power_in"),
        ),
        peer_netlist(
            assignments=(("PORT_A", "PORT_B"), (None, None)),
            part_id="SYNTHETIC-PART-001",
        ),
        peer_netlist(assignments=(("PORT_A", "PORT_B"), (None, None)), dnp=("J2",)),
        peer_netlist(
            assignments=(("PORT_A", "PORT_B"), (None, None)),
            incomplete_inventory=True,
        ),
        peer_netlist(
            assignments=(("PORT_A", "PORT_B"), (None, None)),
            missing_metadata_pin="J2.2",
        ),
    )

    for source in controls:
        report = lint_report(source)
        assert not any(item.rule_id == RULE_ID for item in report.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize("functions", (("1", "7"), ("Pin_1", "Pin_2")))
def test_generic_function_aliases_use_only_the_documented_native_metadata(
    functions: tuple[str, str],
) -> None:
    report = lint_report(
        peer_netlist(
            assignments=(("PORT_A", "PORT_B"), (None, None)),
            functions=functions,
        )
    )

    assert sum(item.rule_id == RULE_ID for item in report.findings) == 1


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_unanchored_all_open_alias_is_stable_under_mapping_order() -> None:
    source = _unanchored_all_open_source()
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(source.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(source.pin_electrical_types.items()))),
        }
    )

    first = next(item for item in lint_report(source).findings if item.rule_id == RULE_ID)
    second = next(item for item in lint_report(reordered).findings if item.rule_id == RULE_ID)
    assert (second.fingerprint, second.evidence) == (first.fingerprint, first.evidence)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_candidate_is_bound_to_the_exact_unanchored_scan_row() -> None:
    source = _unanchored_all_open_source()
    scan = scan_connector_footprint_peer_pin_assignments(source)
    finding = scan.unanchored_all_open[0]

    candidate = ConnectorFootprintPeerPinCandidate.from_scan(
        scan,
        finding,
        subject="Synthetic connector alias pin 2",
        message="Synthetic evidence binding check.",
    )

    assert isinstance(scan, ConnectorFootprintPeerPinScan)
    assert candidate.rule_id == RULE_ID
    assert candidate.scan_evidence is not None
    assert candidate.scan_evidence.finding is finding
    candidate.scan_evidence.validate_current_source()
