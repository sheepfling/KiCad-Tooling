"""Guard the SPI clock/select typed candidate evidence boundary."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_spi_clock_select_candidate_evidence import (
    SpiClockSelectLabelMismatchCandidate,
    SpiClockSelectLabelMismatchEvidence,
    project_spi_clock_select_label_mismatch_evidence,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.spi_clock_select_label_mismatch import (
    spi_clock_select_label_mismatch_candidates,
)
from tests.design_lint_fixtures.spi_clock_select_label_mismatch import (
    spi_clock_select_label_netlist,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
]

RULE_ID = "bus.spi_clock_select_label_mismatch"
OWNER_PATH = "kicad_tooling/hwrepo/design_lint_spi_clock_select_candidate_evidence.py"


def test_rule_references_a_bounded_spi_evidence_owner() -> None:
    owner = HWREPO / "design_lint_spi_clock_select_candidate_evidence.py"
    tree = ast.parse(owner.read_text(encoding="utf-8"), filename=owner.name)
    classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert classes >= {
        "SpiClockSelectLabelMismatchEvidence",
        "SpiClockSelectLabelMismatchCandidate",
    }
    assert "project_spi_clock_select_label_mismatch_evidence" in functions
    assert rule.theme == "interfaces"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/spi_clock_select_label_mismatch.py#"
        "spi_clock_select_label_mismatch_candidates"
    )
    assert f"{OWNER_PATH}#SpiClockSelectLabelMismatchCandidate" in rule.implementation_refs


def test_predicate_delegates_only_to_the_typed_candidate_projection() -> None:
    path = HWREPO / "spi_clock_select_label_mismatch.py"
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "spi_clock_select_label_mismatch_candidates"
    )
    calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]

    assert line_count(path) < IMPLEMENTATION_MAX_LINES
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


def test_candidate_retains_and_revalidates_the_exact_spi_source() -> None:
    observed: NetlistContract = spi_clock_select_label_netlist()
    candidates = spi_clock_select_label_mismatch_candidates(observed)
    candidate = candidates[0]

    assert isinstance(candidate, SpiClockSelectLabelMismatchCandidate)
    assert candidate.source_evidence is not None
    assert candidate.source_evidence.observed is observed
    assert candidate.source_evidence == SpiClockSelectLabelMismatchEvidence(
        observed=observed,
        reference="U1",
        pin="U1.1",
        pin_function="SPI1_SCK",
        pin_role="clock",
        pin_channel="index1",
        net="SPI1_CS",
        net_role="chip_select",
        net_channel="index1",
    )
    assert (
        candidate.evidence
        == project_spi_clock_select_label_mismatch_evidence(candidate.source_evidence).evidence
    )
    assert tuple(candidate.evidence) == (
        "reference",
        "pin",
        "pin_function",
        "pin_role",
        "pin_channel",
        "net",
        "net_role",
        "net_channel",
    )

    with pytest.raises(ValueError, match="exact current pin assignment"):
        replace(
            candidate.source_evidence,
            observed=observed.model_copy(
                update={"nets": {"SPI1_SCK": ("U1.1",), "SPI1_CS": ("U1.2",)}}
            ),
        )
    with pytest.raises(ValueError, match="pin role and channel"):
        replace(candidate.source_evidence, pin_role="chip_select")


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_evidence_rejects_opposite_role_label_from_another_spi_channel() -> None:
    observed = spi_clock_select_label_netlist()
    candidate = spi_clock_select_label_mismatch_candidates(observed)[0]
    cross_channel = observed.model_copy(
        update={"nets": {"SPI2_CS": ("U1.1",), "SPI1_NSS": ("U1.2",)}}
    )

    with pytest.raises(ValueError, match="same SPI channel"):
        replace(
            candidate.source_evidence,
            observed=cross_channel,
            net="SPI2_CS",
            net_channel="index2",
        )
