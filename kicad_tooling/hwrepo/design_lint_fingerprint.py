"""Canonical identity for design-lint candidates and retained findings."""

import hashlib
import json
from collections.abc import Mapping


def design_lint_fingerprint(
    rule_id: str, subject: str, evidence: Mapping[str, tuple[str, ...]]
) -> str:
    """Bind an exact decision to the rule, subject and normalized evidence."""
    payload = {
        "rule_id": rule_id,
        "subject": subject,
        "evidence": {key: sorted(value) for key, value in sorted(evidence.items())},
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
