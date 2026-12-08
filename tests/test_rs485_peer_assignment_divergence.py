"""Deterministic review of asymmetric RS-485 A/B net assignments."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_rs485_candidates import rs485_peer_assignment_candidates
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.rs485_peer_assignments import rs485_peer_assignment_divergences
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.rs485_peer_assignment import rs485_peer_assignment_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint]

RULE_ID = "bus.rs485_peer_assignment_divergence"


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_shared_a_line_with_split_b_assignments_is_reviewed() -> None:
    observed = rs485_peer_assignment_netlist()
    report = evaluate("synthetic-rs485-peer-lines", coach(observed), DesignLintPolicy())
    findings = tuple(item for item in report.findings if item.rule_id == RULE_ID)

    assert report.status == "REVIEW"
    assert len(findings) == 1
    assert findings[0].evidence == {
        "shared_role": ("A",),
        "shared_net": ("RS485_A",),
        "complementary_role": ("B",),
        "complementary_nets": ("RS485_B", "RS485_C"),
        "participants": (
            "U1:U1.1=A/RS485_A;U1.2=B/RS485_B",
            "U2:U2.1=A/RS485_A;U2.2=B/RS485_B",
            "U3:U3.1=A/RS485_A;U3.2=B/RS485_C",
        ),
    }
    assert "do not establish bus membership" in findings[0].message


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_shared_b_line_with_split_a_assignments_is_reviewed() -> None:
    observed = rs485_peer_assignment_netlist(
        assignments=(
            ("RS485_A", "RS485_B"),
            ("RS485_C", "RS485_B"),
        )
    )

    divergences = rs485_peer_assignment_divergences(observed)

    assert len(divergences) == 1
    assert divergences[0].shared_role == "B"
    assert divergences[0].shared_net == "RS485_B"
    assert divergences[0].complementary_role == "A"
    assert divergences[0].complementary_nets == ("RS485_A", "RS485_C")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_common_and_separate_pair_assignments_are_controls() -> None:
    common = rs485_peer_assignment_netlist(
        assignments=(
            ("RS485_A", "RS485_B"),
            ("RS485_A", "RS485_B"),
            ("RS485_A", "RS485_B"),
        )
    )
    separate = rs485_peer_assignment_netlist(
        assignments=(
            ("BUS1_A", "BUS1_B"),
            ("BUS1_A", "BUS1_B"),
            ("BUS2_A", "BUS2_B"),
            ("BUS2_A", "BUS2_B"),
        )
    )

    assert not any(
        item.rule_id == RULE_ID
        for item in evaluate(
            "synthetic-rs485-peer-lines", coach(common), DesignLintPolicy()
        ).findings
    )
    assert not any(
        item.rule_id == RULE_ID
        for item in evaluate(
            "synthetic-rs485-peer-lines", coach(separate), DesignLintPolicy()
        ).findings
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_dnp_incomplete_identity_and_ambiguous_pins_are_skipped() -> None:
    source = rs485_peer_assignment_netlist()
    dnp = source.model_copy(update={"dnp_components": ("U3",)})
    no_identity = source.model_copy(
        update={
            "components": {
                reference: item.model_copy(update={"value": "Synthetic device"})
                for reference, item in source.components.items()
            },
            "component_symbols": {
                reference: "Generic:TwoPinDevice" for reference in source.component_symbols
            },
        }
    )
    ambiguous = source.model_copy(update={"nets": {**source.nets, "ALSO_B": ("U3.2",)}})

    assert rs485_peer_assignment_divergences(dnp) == ()
    assert rs485_peer_assignment_divergences(no_identity) == ()
    assert rs485_peer_assignment_divergences(ambiguous) == ()


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_review_policy_off_block_and_exact_ignore_are_project_configurable() -> None:
    observed = rs485_peer_assignment_netlist()
    default = evaluate("synthetic-rs485-peer-lines", coach(observed), DesignLintPolicy())
    finding = next(item for item in default.findings if item.rule_id == RULE_ID)
    assert finding.mode == "review"

    blocked = evaluate(
        "synthetic-rs485-peer-lines",
        coach(observed),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="block",
                    reason="Synthetic project promotes this review rule",
                ),
            )
        ),
    )
    off = evaluate(
        "synthetic-rs485-peer-lines",
        coach(observed),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="off",
                    reason="Synthetic project disables this review rule",
                ),
            )
        ),
    )
    ignored = evaluate(
        "synthetic-rs485-peer-lines",
        coach(observed),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic isolated segment is intentional",
                ),
            )
        ),
    )

    assert blocked.status == "FAIL"
    assert off.status == "PASS"
    assert next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == (
        "IGNORED"
    )


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_input_reordering_keeps_evidence_and_fingerprint_stable() -> None:
    source = rs485_peer_assignment_netlist()
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
        }
    )
    (original_candidate,) = rs485_peer_assignment_candidates(source)
    (reordered_candidate,) = rs485_peer_assignment_candidates(reordered)
    original_report = evaluate("synthetic-rs485-peer-lines", coach(source), DesignLintPolicy())
    reordered_report = evaluate("synthetic-rs485-peer-lines", coach(reordered), DesignLintPolicy())
    original_finding = next(item for item in original_report.findings if item.rule_id == RULE_ID)
    reordered_finding = next(item for item in reordered_report.findings if item.rule_id == RULE_ID)

    assert original_candidate.evidence == reordered_candidate.evidence
    assert (original_finding.fingerprint, original_finding.evidence) == (
        reordered_finding.fingerprint,
        reordered_finding.evidence,
    )
