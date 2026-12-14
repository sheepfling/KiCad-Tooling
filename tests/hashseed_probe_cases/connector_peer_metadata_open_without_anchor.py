"""Source-bound reports for unanchored exact-part metadata review."""

from __future__ import annotations

from hashlib import sha256

from kicad_tooling.hwrepo.contracts import model_json_bytes
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from tests.connector_footprint_peer_pin_function_metadata_support import metadata_peer_netlist
from tests.design_lint_fixtures import coach
from tests.json_types import JsonObject

RULE_ID = "connector.footprint_peer_pin_metadata_open_part_id_without_anchor"


def _report(*, metadata_differs: bool) -> JsonObject:
    observed = metadata_peer_netlist(
        generic_peer="J2" if metadata_differs else "none",
        assignments=(("GND_A", "GND_B"), ("+5V", None)),
        named_functions=("VCC", "Pin_2" if metadata_differs else "VCC"),
        target_types=("power_in", "passive" if metadata_differs else "power_in"),
    )
    source_digest = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-peer-metadata-open-without-anchor",
        coach(observed, source_digest),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic determinism test enables the opt-in cue.",
                ),
            )
        ),
    )
    return report.model_dump(mode="json")


def report_cases() -> JsonObject:
    """Return a lower-confidence fault and matching-metadata control."""
    return {
        "connector_peer_metadata_open_without_anchor_fault": _report(metadata_differs=True),
        "connector_peer_metadata_open_without_anchor_control": _report(metadata_differs=False),
    }
