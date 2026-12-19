"""Validate retained source-marker finding identities and source bindings."""

from collections.abc import Mapping

from .design_lint_finding_models import DesignLintFinding
from .design_lint_fingerprint import design_lint_fingerprint

_SOURCE_MARKER_RULES = frozenset(
    {
        "schematic.object_uuid_collision",
        "schematic.duplicate_no_connect",
        "schematic.duplicate_junction",
        "schematic.orphan_junction",
        "schematic.orphan_no_connect",
        "schematic.orphan_label",
        "schematic.degenerate_segment",
        "schematic.label_anchor_name_collision",
        "schematic.no_connect_on_label",
        "schematic.no_connect_on_wire",
    }
)


def validate_schematic_marker_findings(
    source_hashes: Mapping[str, str], findings: tuple[DesignLintFinding, ...]
) -> None:
    """Reject detached or altered complete marker findings in retained reports."""
    for finding in findings:
        if finding.rule_id not in _SOURCE_MARKER_RULES:
            continue
        if finding.fingerprint != design_lint_fingerprint(
            finding.rule_id, finding.subject, finding.evidence
        ):
            raise ValueError("Schematic marker fingerprint must match retained evidence")
        state = finding.evidence.get("scan_state")
        if state == ("incomplete",):
            continue
        if state != ("complete",):
            raise ValueError("Schematic marker finding requires an explicit scan state")
        paths = finding.evidence.get("schematic", ())
        digests = finding.evidence.get("schematic_sha256", ())
        if len(paths) != 1 or len(digests) != 1 or source_hashes.get(paths[0]) != digests[0]:
            raise ValueError("Schematic marker source must match the report source inventory")
