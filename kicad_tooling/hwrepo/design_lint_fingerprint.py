"""Canonical identity for design-lint candidates and retained findings."""

import hashlib
import json
from collections.abc import Mapping

# These source-bound rule-coverage findings retain native receipts for review.
# Receipt digests may change on each run without changing the reviewed rule.
_NATIVE_RULE_COVERAGE_IDS = frozenset(
    {
        "pcb.creepage_rule_underconfigured",
        "pcb.mechanical_edge_clearance_rule_coverage",
        "pcb.silkscreen_clearance_minimum_underconfigured",
        "pcb.physical_clearance_rule_underconfigured",
        "pcb.physical_hole_clearance_rule_underconfigured",
    }
)
_RUN_RECEIPT_FIELDS = frozenset(
    {
        "native_summary_sha256",
        "native_drc_sha256",
        "native_summary_path",
        "native_drc_path",
    }
)


def design_lint_fingerprint(
    rule_id: str, subject: str, evidence: Mapping[str, tuple[str, ...]]
) -> str:
    """Bind an exact decision to the rule, subject and normalized evidence."""
    payload = {
        "rule_id": rule_id,
        "subject": subject,
        "evidence": {
            key: sorted(value)
            for key, value in sorted(evidence.items())
            if rule_id not in _NATIVE_RULE_COVERAGE_IDS or key not in _RUN_RECEIPT_FIELDS
        },
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
