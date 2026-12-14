"""Cross-process fault and control reports for peer inventory variance."""

from __future__ import annotations

from hashlib import sha256

from kicad_tooling.hwrepo.contracts import model_json_bytes
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy, DesignLintRuleOverride
from tests.connector_peer_pin_inventory_variance_support import inventory_variance_netlist
from tests.design_lint_fixtures import coach
from tests.json_types import JsonObject

RULE_ID = "connector.footprint_peer_pin_inventory_variance_part_id"


def _report(*, inventory_differs: bool) -> JsonObject:
    observed = inventory_variance_netlist(
        inventories=(("1", "2"), ("1",)) if inventory_differs else (("1", "2"), ("1", "2"))
    )
    source_digest = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-peer-inventory-variance",
        coach(observed, source_digest),
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=RULE_ID,
                    mode="review",
                    reason="Synthetic determinism case explicitly enables the heuristic.",
                ),
            )
        ),
    )
    return report.model_dump(mode="json")


def report_cases() -> JsonObject:
    """Return an inventory-difference fault and matching-inventory control."""
    return {
        "connector_peer_pin_inventory_variance_fault": _report(inventory_differs=True),
        "connector_peer_pin_inventory_variance_control": _report(inventory_differs=False),
    }
