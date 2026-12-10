"""Stable finding identity shared by candidate and report boundaries."""

from __future__ import annotations

import hashlib
import json

from .design_lint_rule_types import DesignLintRuleId
from .design_lint_types import Candidate
from .finding_evidence import FindingEvidence
from .model_primitives import Digest


def finding_fingerprint(
    *,
    rule_id: DesignLintRuleId,
    subject: str,
    evidence: FindingEvidence,
) -> Digest:
    """Hash the exact rule, subject, and frozen evidence used for ignore identity."""
    payload = {
        "rule_id": rule_id,
        "subject": subject,
        "evidence": {key: sorted(value) for key, value in sorted(evidence.items())},
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def candidate_fingerprint(candidate: Candidate) -> Digest:
    """Return the stable identity for one source-projected candidate."""
    return finding_fingerprint(
        rule_id=candidate.rule_id,
        subject=candidate.subject,
        evidence=candidate.evidence,
    )
