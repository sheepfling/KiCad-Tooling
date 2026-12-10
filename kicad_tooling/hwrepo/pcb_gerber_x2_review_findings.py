"""Apply project rule modes and exact ignores to exported-topology findings."""

from __future__ import annotations

from .design_lint_finding_identity import candidate_fingerprint
from .design_lint_finding_models import DesignLintFinding
from .design_lint_policy_indexes import DesignLintPolicyIndexes
from .design_lint_rule_types import DesignLintRuleId, DesignLintRuleMode
from .design_lint_types import Candidate
from .pcb_gerber_x2_review_models import EXPORT_CONNECTIVITY_RULE_IDS
from .pcb_gerber_x2_topology_models import PcbGerberX2TopologyFinding

RULE_ID_BY_FINDING_CODE: dict[str, DesignLintRuleId] = {
    "pcb.export_connectivity.open": "pcb.export_copper_open",
    "pcb.export_connectivity.short": "pcb.export_copper_short",
    "pcb.export_connectivity.possible_short": "pcb.export_copper_short",
    "pcb.export_connectivity.via_drill_missing": "pcb.export_plated_span",
    "pcb.export_connectivity.contact_missing_copper": "pcb.export_contact_identity",
    "pcb.export_connectivity.contact_net_mismatch": "pcb.export_contact_identity",
    "pcb.export_connectivity.return_endpoint_missing": "pcb.export_return_domain",
    "pcb.export_connectivity.return_endpoint_net_mismatch": "pcb.export_return_domain",
    "pcb.export_connectivity.return_domain_open": "pcb.export_return_domain",
    "pcb.export_connectivity.pin_relationship_mismatch": "pcb.export_pin_relationship",
    "pcb.export_connectivity.uncontacted_copper": "pcb.export_uncontacted_copper",
    "pcb.export_connectivity.no_d356_contact": "pcb.export_copper_no_d356_contact",
}


def apply_export_topology_policy(
    findings: tuple[PcbGerberX2TopologyFinding, ...],
    rule_modes: dict[DesignLintRuleId, DesignLintRuleMode],
    policy: DesignLintPolicyIndexes,
) -> tuple[DesignLintFinding, ...]:
    """Project typed topology findings into shared rule and ignore semantics."""
    projected: list[DesignLintFinding] = []
    for finding in findings:
        rule_id = RULE_ID_BY_FINDING_CODE.get(finding.code)
        if rule_id is None or rule_id not in EXPORT_CONNECTIVITY_RULE_IDS:
            raise ValueError(f"PCB export finding has no catalog rule: {finding.code}")
        mode = rule_modes[rule_id]
        evidence = {
            "finding_code": (finding.code,),
            "nets": finding.nets,
            "layers": finding.layers,
            "contacts": finding.contacts,
            "source_evidence_sha256": finding.evidence_sha256,
        }
        candidate = Candidate(
            rule_id=rule_id,
            subject=finding.code,
            message=finding.summary,
            evidence=evidence,
        )
        fingerprint = candidate_fingerprint(candidate)
        ignore = policy.ignore_index.get(fingerprint)
        if ignore is not None and ignore.rule_id != rule_id:
            ignore = None
        disposition = "RULE_OFF" if mode == "off" else "IGNORED" if ignore is not None else "OPEN"
        projected.append(
            DesignLintFinding(
                rule_id=rule_id,
                fingerprint=fingerprint,
                subject=candidate.subject,
                message=candidate.message,
                evidence=evidence,
                mode=mode,
                disposition=disposition,
                reason=None if ignore is None or mode == "off" else ignore.reason,
            )
        )
    return tuple(projected)
