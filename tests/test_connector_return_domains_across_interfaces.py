"""Opt-in review for split passive returns across unlike connector families."""

from __future__ import annotations

from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_return_domain_variants import (
    connector_return_domain_variants,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintFinding
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_return_candidate_evidence import (
    ConnectorReturnDomainsEvidence,
)
from kicad_tooling.hwrepo.design_lint_return_domain_candidates import return_domain_candidates
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.models import DesignLintIgnore, DesignLintPolicy, DesignLintRuleOverride
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.return_net_models import ReturnNetGroup
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.connector_return_domains import connector_return_domains

RULE_ID = "connector.return_domains_across_interfaces"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _report(
    source: NetlistContract | None = None,
    policy: DesignLintPolicy | None = None,
) -> DesignLintReport:
    observed = connector_return_domains() if source is None else source
    return evaluate(
        "synthetic-cross-interface-return-domains",
        coach(observed),
        DesignLintPolicy() if policy is None else policy,
    )


def _finding(report: DesignLintReport) -> DesignLintFinding:
    return next(item for item in report.findings if item.rule_id == RULE_ID)


def test_split_unindexed_connector_returns_are_reviewed_by_default() -> None:
    source = connector_return_domains()
    candidates = return_domain_candidates(source)
    candidate = next(item for item in candidates if item.rule_id == RULE_ID)
    report = _report(source)
    finding = _finding(report)

    assert isinstance(candidate, Candidate)
    assert report.status == "REVIEW"
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence == {
        "RS485_RETURN": ("J3.1",),
        "UART_0V": ("J2.1",),
        "USB_GND": ("J1.1",),
    }
    assert "does not require them to be joined" in finding.message
    assert "net.numbered_returns" not in {item.rule_id for item in report.findings}
    assert "net.return_labels_without_pin_roles" not in {item.rule_id for item in report.findings}
    assert "connector.footprint_named_return_assignment_divergence" not in {
        item.rule_id for item in report.findings
    }


def test_common_connector_return_is_a_valid_control() -> None:
    report = _report(connector_return_domains(return_nets=("GND", "GND", "GND")))

    assert not any(item.rule_id == RULE_ID for item in report.findings)


def test_one_connector_split_across_return_nets_is_not_cross_interface_evidence() -> None:
    source = connector_return_domains(dnp=("J2", "J3"), split_first_connector=True)

    assert RULE_ID not in {item.rule_id for item in _report(source).findings}


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            connector_return_domains(shared_identity=True),
            id="exact-peer-identity-is-owned-by-the-existing-peer-rule",
        ),
        pytest.param(
            connector_return_domains(return_nets=("USB1_GND", "USB2_GND", "RS485_RETURN")),
            id="indexed-family-remains-with-numbered-return-rule",
        ),
        pytest.param(connector_return_domains(dnp=("J2", "J3")), id="one-fitted-interface"),
        pytest.param(
            connector_return_domains(return_electrical_type="input"),
            id="non-passive-return-pin-type",
        ),
        pytest.param(
            connector_return_domains(incomplete_inventory="J2", dnp=("J3",)),
            id="return-pin-absent-from-native-inventory",
        ),
        pytest.param(
            connector_return_domains().model_copy(
                update={"component_symbols": {"U1": "Device:IC", "U2": "Device:IC"}}
            ),
            id="no-connector-identity",
        ),
    ],
)
def test_ambiguous_or_overlapping_cases_stay_outside_the_new_candidate(
    source: NetlistContract,
) -> None:
    assert RULE_ID not in {item.rule_id for item in _report(source).findings}


def test_rule_policy_can_review_block_disable_or_ignore_exact_evidence() -> None:
    source = connector_return_domains()
    review = DesignLintRuleOverride(
        rule_id=RULE_ID,
        mode="review",
        reason="Synthetic project requests review of connector return domains.",
    )
    reviewed = _report(source, DesignLintPolicy(rules=(review,)))
    finding = _finding(reviewed)
    blocked = _report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project gates unresolved return domains.",
                ),
            )
        ),
    )
    ignored = _report(
        source,
        DesignLintPolicy(
            rules=(review,),
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic project reviewed these as isolated interfaces.",
                ),
            ),
        ),
    )
    disabled = _report(
        source,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic project has no shared return-domain review scope.",
                ),
            )
        ),
    )

    assert reviewed.status == "REVIEW"
    assert finding.disposition == "OPEN"
    assert blocked.status == "FAIL"
    assert _finding(ignored).disposition == "IGNORED"
    assert _finding(disabled).disposition == "RULE_OFF"


def test_return_domain_evidence_rejects_forged_or_stale_groups() -> None:
    source = connector_return_domains()
    group = connector_return_domain_variants(source)[0]
    evidence = ConnectorReturnDomainsEvidence(observed=source, group=group)

    with pytest.raises(ValueError, match="match the current netlist"):
        replace(
            evidence,
            group=ReturnNetGroup(stem="forged", nets={"USB_GND": ("J1.1",)}),
        )


def test_candidate_fingerprint_and_evidence_are_order_stable() -> None:
    source = connector_return_domains()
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
    first = _finding(_report(source))
    second = _finding(_report(reordered))

    assert (first.fingerprint, first.evidence, first.message) == (
        second.fingerprint,
        second.evidence,
        second.message,
    )


@pytest.mark.parametrize(
    "case", ("assigned_and_open", "duplicate_net", "case_collision", "no_connect")
)
def test_unreliable_return_evidence_cannot_create_cross_interface_review(case: str) -> None:
    source = connector_return_domains(dnp=("J3",))
    if case == "assigned_and_open":
        source = source.model_copy(update={"unconnected_nets": {"open": ("J2.1",)}})
    elif case == "duplicate_net":
        source = source.model_copy(update={"nets": {**source.nets, "other": ("J2.1",)}})
    elif case == "case_collision":
        source = source.model_copy(
            update={"pin_functions": {**source.pin_functions, "j2.1": "GND"}}
        )
    else:
        source = source.model_copy(
            update={"pin_electrical_types": {**source.pin_electrical_types, "J2.1": "no_connect"}}
        )
    assert not connector_return_domain_variants(source)


def test_unreliable_pin_does_not_hide_other_valid_return_domains() -> None:
    source = connector_return_domains()
    source = source.model_copy(update={"unconnected_nets": {"open": ("J2.1",)}})
    (group,) = connector_return_domain_variants(source)
    pins = {pin for members in group.nets.values() for pin in members}
    assert pins == {"J1.1", "J3.1"}
