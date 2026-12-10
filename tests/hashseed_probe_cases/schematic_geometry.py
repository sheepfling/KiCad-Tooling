"""Schematic geometry reports for deterministic synthetic verification."""

from __future__ import annotations

import hashlib
from pathlib import Path

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from kicad_tooling.hwrepo.schematic_geometry import scan_wire_ends_on_pin_lines
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.schematic_geometry_fixtures import (
    CONNECTOR_BODY_PIN_ENDPOINTS,
    CONNECTOR_BODY_PIN_ENDPOINTS_CONTROL,
    JUNCTION_MARKED_CROSSING,
    UNMARKED_CROSSING,
)
from tests.json_types import JsonObject

_ROOT = Path(__file__).resolve().parents[2]
_KICAD_VERSION = "10.0.6"
_CROSSING_RULE_ID = "schematic.unmarked_wire_crossing"
_BODY_RULE_ID = "schematic.wire_through_symbol_body"


def _report(source_path: Path, rule_id: DesignLintRuleId) -> JsonObject:
    observed = NetlistContract(components={}, nets={})
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    relative_path = source_path.relative_to(_ROOT).as_posix()
    scan = scan_wire_ends_on_pin_lines(
        source_path.read_bytes(),
        source_path=relative_path,
        kicad_version=_KICAD_VERSION,
        unconnected_pins=frozenset(),
    )
    coach_report = coach(
        observed,
        netlist_sha256,
        project_id="synthetic-schematic-wire-crossing",
    ).model_copy(update={"source_hashes": {scan.source_path: scan.source_sha256}})
    report = evaluate(
        "synthetic-schematic-wire-crossing",
        coach_report,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=rule_id,
                    mode="review",
                    reason="Synthetic source-bound hash-seed regression",
                ),
            )
        ),
        schematic_geometry=scan,
    )
    return report.model_dump(mode="json")


def report_cases() -> JsonObject:
    return {
        "schematic_wire_crossing_fault": _report(UNMARKED_CROSSING, _CROSSING_RULE_ID),
        "schematic_wire_crossing_junction_control": _report(
            JUNCTION_MARKED_CROSSING, _CROSSING_RULE_ID
        ),
        "schematic_body_wire_pin_endpoint_candidate": _report(
            CONNECTOR_BODY_PIN_ENDPOINTS, _BODY_RULE_ID
        ),
        "schematic_body_wire_pin_endpoint_clear_control": _report(
            CONNECTOR_BODY_PIN_ENDPOINTS_CONTROL, _BODY_RULE_ID
        ),
    }
