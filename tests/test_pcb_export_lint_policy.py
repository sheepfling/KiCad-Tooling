"""Project policy resolution for exported PCB connectivity findings."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore
from kicad_tooling.hwrepo.design_lint_policy_indexes import DesignLintPolicyIndexes
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId, DesignLintRuleMode
from kicad_tooling.hwrepo.pcb_gerber_x2_review_findings import apply_export_topology_policy
from kicad_tooling.hwrepo.pcb_gerber_x2_topology_models import PcbGerberX2TopologyFinding

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

RULE_ID: DesignLintRuleId = "pcb.export_copper_open"
NO_D356_RULE_ID: DesignLintRuleId = "pcb.export_copper_no_d356_contact"


def _open_finding(digest: str = "a" * 64) -> PcbGerberX2TopologyFinding:
    return PcbGerberX2TopologyFinding(
        code="pcb.export_connectivity.open",
        severity="REVIEW",
        summary="Synthetic return contacts are split in exported copper",
        nets=("RETURN_A",),
        layers=("F.Cu", "B.Cu"),
        contacts=("J1.1", "J2.1"),
        evidence_sha256=(digest,),
    )


def _no_d356_contact_finding(digest: str = "a" * 64) -> PcbGerberX2TopologyFinding:
    return PcbGerberX2TopologyFinding(
        code="pcb.export_connectivity.no_d356_contact",
        severity="REVIEW",
        summary="Synthetic exported net has no supported D356 contact record",
        nets=("UNREFERENCED",),
        layers=("F.Cu",),
        contacts=(),
        evidence_sha256=(digest,),
    )


@pytest.mark.parametrize(
    ("mode", "expected_disposition"),
    (("review", "OPEN"), ("block", "OPEN"), ("off", "RULE_OFF")),
)
def test_project_mode_is_applied_to_export_findings(
    mode: DesignLintRuleMode,
    expected_disposition: str,
) -> None:
    policy = DesignLintPolicy()
    findings = apply_export_topology_policy(
        (_open_finding(),),
        {RULE_ID: mode},
        DesignLintPolicyIndexes(policy),
    )

    assert len(findings) == 1
    assert findings[0].rule_id == RULE_ID
    assert findings[0].mode == mode
    assert findings[0].disposition == expected_disposition


def test_exact_ignore_applies_only_to_the_captured_finding_fingerprint() -> None:
    policy = DesignLintPolicy()
    base = apply_export_topology_policy(
        (_open_finding(),),
        {RULE_ID: "review"},
        DesignLintPolicyIndexes(policy),
    )[0]
    ignore = DesignLintIgnore(
        rule_id=RULE_ID,
        fingerprint=base.fingerprint,
        reason="Synthetic exported gap was reviewed and accepted for this source state",
    )
    ignored_policy = DesignLintPolicy(ignores=(ignore,))
    ignored = apply_export_topology_policy(
        (_open_finding(),),
        {RULE_ID: "review"},
        DesignLintPolicyIndexes(ignored_policy),
    )[0]
    changed = apply_export_topology_policy(
        (_open_finding("b" * 64),),
        {RULE_ID: "review"},
        DesignLintPolicyIndexes(ignored_policy),
    )[0]

    assert ignored.disposition == "IGNORED"
    assert ignored.reason == ignore.reason
    assert changed.disposition == "OPEN"
    assert changed.fingerprint != ignore.fingerprint


@pytest.mark.design_lint_rule(rule_id="pcb.export_uncontacted_copper")
@pytest.mark.parametrize(
    ("mode", "expected_disposition"),
    (("review", "OPEN"), ("block", "OPEN"), ("off", "RULE_OFF")),
)
def test_uncontacted_copper_uses_its_independent_project_rule_mode(
    mode: DesignLintRuleMode,
    expected_disposition: str,
) -> None:
    finding = PcbGerberX2TopologyFinding(
        code="pcb.export_connectivity.uncontacted_copper",
        severity="REVIEW",
        summary="Synthetic exported copper component is not D356-contacted",
        nets=("RETURN_A",),
        layers=("F.Cu",),
        contacts=(),
        evidence_sha256=("a" * 64,),
    )

    projected = apply_export_topology_policy(
        (finding,),
        {"pcb.export_uncontacted_copper": mode},
        DesignLintPolicyIndexes(DesignLintPolicy()),
    )

    assert len(projected) == 1
    assert projected[0].rule_id == "pcb.export_uncontacted_copper"
    assert projected[0].mode == mode
    assert projected[0].disposition == expected_disposition


@pytest.mark.design_lint_rule(rule_id=NO_D356_RULE_ID)
@pytest.mark.parametrize(
    ("mode", "expected_disposition"),
    (("review", "OPEN"), ("block", "OPEN"), ("off", "RULE_OFF")),
)
def test_no_d356_contact_uses_its_independent_project_rule_mode(
    mode: DesignLintRuleMode,
    expected_disposition: str,
) -> None:
    projected = apply_export_topology_policy(
        (_no_d356_contact_finding(),),
        {NO_D356_RULE_ID: mode},
        DesignLintPolicyIndexes(DesignLintPolicy()),
    )

    assert len(projected) == 1
    assert projected[0].rule_id == NO_D356_RULE_ID
    assert projected[0].mode == mode
    assert projected[0].disposition == expected_disposition


@pytest.mark.design_lint_rule(rule_id=NO_D356_RULE_ID)
def test_no_d356_contact_exact_ignore_is_limited_to_captured_evidence() -> None:
    baseline = apply_export_topology_policy(
        (_no_d356_contact_finding(),),
        {NO_D356_RULE_ID: "review"},
        DesignLintPolicyIndexes(DesignLintPolicy()),
    )[0]
    ignore = DesignLintIgnore(
        rule_id=NO_D356_RULE_ID,
        fingerprint=baseline.fingerprint,
        reason="Synthetic D356 omission was reviewed for this exact export",
    )
    policy = DesignLintPolicy(ignores=(ignore,))
    unchanged = apply_export_topology_policy(
        (_no_d356_contact_finding(),),
        {NO_D356_RULE_ID: "review"},
        DesignLintPolicyIndexes(policy),
    )[0]
    changed = apply_export_topology_policy(
        (_no_d356_contact_finding("b" * 64),),
        {NO_D356_RULE_ID: "review"},
        DesignLintPolicyIndexes(policy),
    )[0]

    assert unchanged.disposition == "IGNORED"
    assert unchanged.reason == ignore.reason
    assert changed.disposition == "OPEN"
    assert changed.fingerprint != ignore.fingerprint
