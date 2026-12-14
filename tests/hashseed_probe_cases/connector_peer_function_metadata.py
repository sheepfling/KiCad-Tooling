"""Source-bound connector function metadata reports for hash-seed tests."""

from __future__ import annotations

from hashlib import sha256

from kicad_tooling.hwrepo.contracts import model_json_bytes
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.connector_footprint_peer_pin_function_metadata_support import metadata_peer_netlist
from tests.design_lint_fixtures import coach
from tests.json_types import JsonObject


def _report(*, generic_peer: str) -> JsonObject:
    observed = metadata_peer_netlist(generic_peer=generic_peer)
    source_digest = sha256(model_json_bytes(observed)).hexdigest()
    report = evaluate(
        "synthetic-connector-peer-function-metadata",
        coach(observed, source_digest),
        DesignLintPolicy(),
    )
    return report.model_dump(mode="json")


def report_cases() -> JsonObject:
    """Return the generic-function fault and matching-function control."""
    return {
        "connector_peer_function_metadata_fault": _report(generic_peer="J1"),
        "connector_peer_function_metadata_control": _report(generic_peer="none"),
    }
