"""Guard the shared typed route for RS-485 open-pair findings."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_rs485_unconnected_pair_candidate_evidence import (
    Rs485UnconnectedPairCandidate,
    Rs485UnconnectedPairFindingEvidence,
    project_rs485_unconnected_pair_evidence,
)
from kicad_tooling.hwrepo.rs485_unconnected_data_pins import (
    RULE_ID as DATA_RULE_ID,
)
from kicad_tooling.hwrepo.rs485_unconnected_data_pins import (
    rs485_unconnected_data_pin_candidates,
)
from kicad_tooling.hwrepo.rs485_unconnected_line_pin import (
    RULE_ID as LINE_RULE_ID,
)
from kicad_tooling.hwrepo.rs485_unconnected_line_pin import (
    rs485_unconnected_line_pin_candidates,
)
from kicad_tooling.package_assets import REQUIRED_WHEEL_ASSETS
from tests.design_lint_fixtures.rs485_unconnected_data_pins import rs485_unconnected_data_netlist
from tests.design_lint_fixtures.rs485_unconnected_line_pin import rs485_unconnected_line_netlist
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.evidence_lint,
    pytest.mark.interface_lint,
]

OWNER = "design_lint_rs485_unconnected_pair_candidate_evidence.py"
OWNER_PATH = f"kicad_tooling/hwrepo/{OWNER}"
PREDICATES = {
    "rs485_unconnected_data_pins.py": "rs485_unconnected_data_pin_candidates",
    "rs485_unconnected_line_pin.py": "rs485_unconnected_line_pin_candidates",
}


def test_rs485_open_pair_evidence_has_one_bounded_protocol_owner() -> None:
    owner = HWREPO / OWNER
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=OWNER)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert classes == {"Rs485UnconnectedPairFindingEvidence", "Rs485UnconnectedPairCandidate"}
    assert functions == {"project_rs485_unconnected_pair_evidence"}
    assert OWNER_PATH in REQUIRED_WHEEL_ASSETS
    assert Rs485UnconnectedPairFindingEvidence.__module__.endswith(OWNER.removesuffix(".py"))
    assert Rs485UnconnectedPairCandidate.__module__.endswith(OWNER.removesuffix(".py"))
    assert project_rs485_unconnected_pair_evidence.__module__.endswith(OWNER.removesuffix(".py"))


@pytest.mark.parametrize(("filename", "predicate"), PREDICATES.items())
def test_each_rs485_predicate_delegates_candidate_projection(filename: str, predicate: str) -> None:
    path = HWREPO / filename
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=filename)
    function = next(
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == predicate
    )
    calls = tuple(node for node in ast.walk(function) if isinstance(node, ast.Call))

    assert any(
        isinstance(node.func, ast.Attribute) and node.func.attr == "from_source_evidence"
        for node in calls
    )
    assert not any(
        isinstance(node.func, ast.Name) and node.func.id == "Candidate" for node in calls
    )
    assert not any(
        isinstance(node, ast.keyword) and node.arg == "evidence" for node in ast.walk(function)
    )


@pytest.mark.parametrize(
    ("rule_id", "predicate", "default_mode"),
    (
        (DATA_RULE_ID, "rs485_unconnected_data_pin_candidates", "off"),
        (LINE_RULE_ID, "rs485_unconnected_line_pin_candidates", "review"),
    ),
)
def test_rs485_rules_keep_predicate_ownership_and_reference_typed_projection(
    rule_id: str, predicate: str, default_mode: str
) -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == rule_id)

    assert rule.theme == "interfaces"
    assert rule.default_mode == default_mode
    assert (
        rule.implementation_owner
        == f"kicad_tooling/hwrepo/{predicate_module(predicate)}#{predicate}"
    )
    assert {
        f"{OWNER_PATH}#Rs485UnconnectedPairFindingEvidence",
        f"{OWNER_PATH}#Rs485UnconnectedPairCandidate",
        f"{OWNER_PATH}#project_rs485_unconnected_pair_evidence",
    } <= set(rule.implementation_refs)


def predicate_module(predicate: str) -> str:
    return next(filename for filename, owner in PREDICATES.items() if owner == predicate)


def test_data_candidate_retains_its_input_netlist_and_current_pair() -> None:
    source = rs485_unconnected_data_netlist()
    finding = rs485_unconnected_data_pin_candidates(source)[0]
    assert isinstance(finding, Rs485UnconnectedPairCandidate)
    assert finding.source_evidence.observed is source
    assert finding.source_evidence.pair_kind == "data"
    assert (
        finding.evidence
        == project_rs485_unconnected_pair_evidence(finding.source_evidence).evidence
    )


@pytest.mark.design_lint_rule(rule_id=DATA_RULE_ID)
def test_data_candidate_rejects_projection_after_source_netlist_changes() -> None:
    source = rs485_unconnected_data_netlist()
    finding = rs485_unconnected_data_pin_candidates(source)[0]
    assert isinstance(finding, Rs485UnconnectedPairCandidate)

    source.nets["HOST_TX"] = ("U1.3",)  # pyright: ignore[reportIndexIssue]
    with pytest.raises(ValueError, match="stale against its source netlist"):
        project_rs485_unconnected_pair_evidence(finding.source_evidence)


def test_line_candidate_retains_its_input_netlist_and_current_pair() -> None:
    source = rs485_unconnected_line_netlist()
    finding = rs485_unconnected_line_pin_candidates(source)[0]

    assert isinstance(finding, Rs485UnconnectedPairCandidate)
    assert finding.source_evidence.observed is source
    assert finding.source_evidence.pair_kind == "line"
    assert (
        finding.evidence
        == project_rs485_unconnected_pair_evidence(finding.source_evidence).evidence
    )


@pytest.mark.design_lint_rule(rule_id=LINE_RULE_ID)
def test_line_candidate_rejects_projection_after_source_netlist_changes() -> None:
    source = rs485_unconnected_line_netlist()
    finding = rs485_unconnected_line_pin_candidates(source)[0]
    assert isinstance(finding, Rs485UnconnectedPairCandidate)

    source.nets["RS485_A"] = ("U1.3",)  # pyright: ignore[reportIndexIssue]
    with pytest.raises(ValueError, match="stale against its source netlist"):
        project_rs485_unconnected_pair_evidence(finding.source_evidence)


def test_rs485_candidate_rejects_a_paired_net_detached_from_source() -> None:
    source = rs485_unconnected_data_netlist()
    finding = rs485_unconnected_data_pin_candidates(source)[0]
    assert isinstance(finding, Rs485UnconnectedPairCandidate)

    with pytest.raises(ValueError, match="one exact source net"):
        replace(finding.source_evidence, paired_net="UNRELATED_NET")
