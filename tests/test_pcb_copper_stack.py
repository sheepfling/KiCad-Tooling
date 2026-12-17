"""Review authored copper stack against the source-bound layer inventory."""

from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import NetlistContract, ProjectKind
from kicad_tooling.hwrepo.pcb_copper_stack_models import PcbCopperStackMap
from kicad_tooling.hwrepo.pcb_copper_stack_review import RULE_ID, copper_stack_candidates
from kicad_tooling.hwrepo.pcb_copper_stack_source import configured_copper_stack
from tests.design_lint_fixtures import coach
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-copper-stack"
TWO = ("F.Cu", "B.Cu")
FOUR = ("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _policy(layers: tuple[str, ...] = FOUR) -> DesignLintPolicy:
    return DesignLintPolicy(
        pcb_copper_stack_map=PcbCopperStackMap(
            basis="Synthetic reviewed stack", copper_layers=layers
        )
    )


def _case(tmp_path: Path, name: str = "two", version: str = "10.0.5"):
    return synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text(), version=version
    )


@pytest.mark.parametrize(
    ("name", "layers", "found"),
    [("two", TWO, False), ("four", FOUR, False), ("two", FOUR, True), ("four", TWO, True)],
)
def test_stack_matches_or_reports_source_bound_difference(
    tmp_path: Path, name: str, layers: tuple[str, ...], found: bool
) -> None:
    root, _, board, config, hashes = _case(tmp_path, name)
    candidates = copper_stack_candidates(root, config, _policy(layers), hashes)
    assert bool(candidates) is found
    if found:
        candidate = candidates[0]
        assert candidate.evidence["source_sha256"] == (digest(board),)
        assert candidate.evidence["required_copper_layers"] == layers
        with pytest.raises(ValueError, match="source-bound projection"):
            replace(candidate, evidence={})
        with pytest.raises(ValueError, match="requires a mismatch"):
            replace(
                candidate.source_evidence,
                requirement=_policy(
                    configured_copper_stack(board.read_text())
                ).pcb_copper_stack_map,
            )


@pytest.mark.parametrize(
    "layers",
    [
        (),
        ("F.Cu",),
        ("B.Cu", "F.Cu"),
        ("F.Cu", "In1.Cu", "B.Cu"),
        ("F.Cu", "In2.Cu", "In1.Cu", "B.Cu"),
    ],
)
def test_invalid_authored_stack_is_rejected(layers: tuple[str, ...]) -> None:
    with pytest.raises(ValidationError):
        PcbCopperStackMap(basis="Synthetic", copper_layers=layers)


def test_invalid_saved_stack_is_rejected() -> None:
    for text in (
        "(kicad_pcb)",
        '(kicad_pcb (layers (0 "F.Cu" signal)))',
        '(kicad_pcb (layers (0 "F.Cu" signal) (1 "F.Cu" signal) (31 "B.Cu" signal)))',
    ):
        with pytest.raises(ValueError):
            configured_copper_stack(text)


def test_stale_and_unassessed_inputs(tmp_path: Path) -> None:
    root, _, board, config, hashes = _case(tmp_path)
    assert copper_stack_candidates(root, config, DesignLintPolicy(), hashes) == ()
    board.write_text("changed")
    with pytest.raises(ValueError, match="differ from source-bound"):
        copper_stack_candidates(root, config, _policy(), hashes)
    root2, _, _, config2, hashes2 = _case(tmp_path / "other", version="10.0.6")
    with pytest.raises(ValueError, match="do not support KiCad"):
        copper_stack_candidates(root2, config2, _policy(), hashes2)


def test_non_pcb_is_out_of_scope(tmp_path: Path) -> None:
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, "{}", kind=ProjectKind.SCHEMATIC
    )
    assert copper_stack_candidates(root, config, _policy(), hashes) == ()


@pytest.mark.parametrize("mode", ["review", "block", "off", "ignore"])
def test_project_policy_controls_disposition(tmp_path: Path, mode: str) -> None:
    root, _, _, config, hashes = _case(tmp_path)
    policy = _policy()
    (candidate,) = copper_stack_candidates(root, config, policy, hashes)
    netlist = coach(NetlistContract(components={}, nets={}))
    baseline = evaluate("synthetic", netlist, policy, pcb_native_drc_candidates=(candidate,))
    finding = next(item for item in baseline.findings if item.rule_id == RULE_ID)
    if mode == "ignore":
        policy = DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID, fingerprint=finding.fingerprint, reason="Synthetic exception"
                ),
            )
        )
    else:
        policy = DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason="Synthetic policy"),)
        )
    report = evaluate("synthetic", netlist, policy, pcb_native_drc_candidates=(candidate,))
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.disposition == {"off": "RULE_OFF", "ignore": "IGNORED"}.get(mode, "OPEN")
    if mode != "ignore":
        assert finding.mode == mode


def test_layer_aliases_do_not_change_stack() -> None:
    source = (FIXTURES / "four.kicad_pcb").read_text()
    assert (
        configured_copper_stack(source.replace('"In1.Cu" power', '"In1.Cu" power "Plane"')) == FOUR
    )
