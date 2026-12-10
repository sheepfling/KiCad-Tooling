"""Bind generic connector peer assignment divergence to report source rows."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from kicad_tooling.hwrepo import models as compatibility_models
from kicad_tooling.hwrepo.connector_peer_pin_divergence_report_models import (
    ConnectorPeerPinAssignmentDivergenceCandidateSource,
)
from kicad_tooling.hwrepo.models import DesignLintReport
from tests.connector_footprint_peer_support import lint_report, peer_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.connector_lint, pytest.mark.evidence_lint]

_RULE_ID = "connector.peer_pin_assignment_divergence"


def _exact_symbol_report() -> DesignLintReport:
    source = peer_netlist()
    functions = dict(source.pin_functions)
    functions.pop("J1.2")
    functions.pop("J2.2")
    observed = source.model_copy(
        update={
            "component_symbols": {"J1": "Synthetic:SamePort", "J2": "Synthetic:SamePort"},
            "pin_functions": functions,
        }
    )
    return lint_report(observed)


def _part_id_report() -> DesignLintReport:
    return lint_report(peer_netlist(functions=("Pin_1", "2"), part_id="SYNTHETIC-PORT-001"))


@pytest.mark.parametrize(
    ("report_factory", "identity_basis", "symbols", "anchors"),
    (
        (_exact_symbol_report, "exact_symbol", (), ()),
        (
            _part_id_report,
            "part_id",
            ("Synthetic:GenericPort", "Synthetic:GenericPortAlias"),
            ("1",),
        ),
    ),
    ids=("exact-symbol", "part-id"),
)
def test_divergence_rows_preserve_peer_context_and_roundtrip(
    report_factory: Callable[[], DesignLintReport],
    identity_basis: str,
    symbols: tuple[str, ...],
    anchors: tuple[str, ...],
) -> None:
    report = report_factory()

    assert report.schema_version == "60"
    finding = next(item for item in report.findings if item.rule_id == _RULE_ID)
    coverage = report.connector_peer_pin_coverage
    assert coverage is not None
    sources = coverage.peer_pin_divergence_candidate_sources
    assert sources is not None
    assert len(sources) == coverage.peer_pin_divergence_finding_count == 1
    source = sources[0]
    assert source.peer_identity_basis == identity_basis
    assert tuple(row.pin for row in source.assignments) == ("J1.2", "J2.2")
    assert tuple(row.assignments for row in source.assignments) == (("DATA_A",), ("DATA_B",))
    assert source.missing_function_pins == ("J1.2", "J2.2")
    assert source.peer_symbols == symbols
    assert source.common_anchor_pin_numbers == anchors
    assert finding.evidence
    assert DesignLintReport.model_validate_json(report.model_dump_json()) == report


def test_same_count_cannot_hide_a_changed_peer_assignment_or_finding() -> None:
    payload = _exact_symbol_report().model_dump(mode="json")
    coverage = payload["connector_peer_pin_coverage"]
    coverage["peer_pin_divergence_candidate_sources"][0]["assignments"][1]["assignments"] = [
        "OTHER_NET"
    ]

    with pytest.raises(
        ValueError,
        match="Generic connector divergence findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))

    payload = _exact_symbol_report().model_dump(mode="json")
    finding = next(item for item in payload["findings"] if item["rule_id"] == _RULE_ID)
    finding["message"] += " altered"

    with pytest.raises(
        ValueError,
        match="Generic connector divergence findings must match retained candidate source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(payload))


def test_schema_31_requires_divergence_rows_and_schema_30_keeps_compatibility() -> None:
    current = _exact_symbol_report().model_dump(mode="json")
    current["connector_peer_pin_coverage"]["peer_pin_divergence_candidate_sources"] = None

    with pytest.raises(
        ValueError,
        match="Design-lint schema v31 requires generic connector divergence source rows",
    ):
        DesignLintReport.model_validate_json(json.dumps(current))

    legacy = _exact_symbol_report().model_dump(mode="json")
    legacy["schema_version"] = "30"
    legacy.pop("protocol_candidate_source_scan", None)
    legacy["connector_peer_pin_coverage"]["peer_pin_divergence_candidate_sources"] = None
    restored = DesignLintReport.model_validate_json(json.dumps(legacy))

    assert restored.schema_version == "30"
    assert restored.connector_peer_pin_coverage is not None
    assert restored.connector_peer_pin_coverage.peer_pin_divergence_candidate_sources is None


def test_divergence_report_owners_have_explicit_focused_modules() -> None:
    repository = Path(__file__).resolve().parents[1]
    owners = (
        "connector_peer_pin_divergence_report_models.py",
        "connector_peer_pin_divergence_report_candidates.py",
        "design_lint_report_connector_peer_pin_validation.py",
    )
    assert all(
        len((repository / "kicad_tooling" / "hwrepo" / owner).read_text().splitlines()) < 500
        for owner in owners
    )
    assert ConnectorPeerPinAssignmentDivergenceCandidateSource.__module__.endswith(
        ".connector_peer_pin_divergence_report_models"
    )
    assert not hasattr(compatibility_models, "ConnectorPeerPinAssignmentDivergenceCandidateSource")
