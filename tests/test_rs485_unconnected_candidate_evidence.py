"""Source-retention and owner-boundary tests for RS-485 open-pin candidates."""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_rs485_unconnected_candidate_evidence import (
    Rs485UnconnectedDataPinCandidate,
    Rs485UnconnectedLinePinCandidate,
    project_rs485_unconnected_data_pin_evidence,
    project_rs485_unconnected_line_pin_evidence,
)
from kicad_tooling.hwrepo.rs485_unconnected_data_pins import (
    rs485_unconnected_data_pin_candidates,
)
from kicad_tooling.hwrepo.rs485_unconnected_line_pin import (
    rs485_unconnected_line_pin_candidates,
)
from tests.design_lint_fixtures.rs485_unconnected_data_pins import (
    rs485_unconnected_data_netlist,
)
from tests.design_lint_fixtures.rs485_unconnected_line_pin import (
    rs485_unconnected_line_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.design_lint_rule(rule_id="bus.rs485_unconnected_data_pin")
def test_data_candidate_retains_its_typed_native_pair() -> None:
    (candidate,) = rs485_unconnected_data_pin_candidates(rs485_unconnected_data_netlist())

    assert isinstance(candidate, Rs485UnconnectedDataPinCandidate)
    assert candidate.source_evidence.pair.open_pin.pin == "U1.2"
    assert candidate.source_evidence.pair.paired_pin.pin == "U1.1"
    projection = project_rs485_unconnected_data_pin_evidence(candidate.source_evidence)
    assert candidate.evidence == projection.evidence
    assert candidate.source_evidence.projection() == projection

    with pytest.raises(ValueError, match="typed projection"):
        replace(candidate, evidence={"tampered": ()})


@pytest.mark.design_lint_rule(rule_id="bus.rs485_unconnected_line_pin")
def test_line_candidate_retains_its_typed_native_pair() -> None:
    (candidate,) = rs485_unconnected_line_pin_candidates(rs485_unconnected_line_netlist())

    assert isinstance(candidate, Rs485UnconnectedLinePinCandidate)
    assert candidate.source_evidence.pair.open_pin.pin == "U1.1"
    assert candidate.source_evidence.pair.paired_pin.pin == "U1.2"
    projection = project_rs485_unconnected_line_pin_evidence(candidate.source_evidence)
    assert candidate.evidence == projection.evidence
    assert candidate.source_evidence.projection() == projection

    with pytest.raises(ValueError, match="typed projection"):
        replace(candidate, evidence={"tampered": ()})


def test_rs485_open_pin_rules_use_source_candidate_factories() -> None:
    expected_factories = {
        "rs485_unconnected_data_pins.py": "Rs485UnconnectedDataPinCandidate",
        "rs485_unconnected_line_pin.py": "Rs485UnconnectedLinePinCandidate",
    }
    for filename, candidate_type in expected_factories.items():
        source = ROOT / "kicad_tooling/hwrepo" / filename
        tree = ast.parse(source.read_text(encoding="utf-8"))
        direct_candidate_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "Candidate"
        ]
        source_factory_calls = {
            node.func.value.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "from_source_evidence"
            and isinstance(node.func.value, ast.Name)
        }

        assert not direct_candidate_calls
        assert source_factory_calls == {candidate_type}
