"""Control candidate projections retain their typed scan sources."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.control_input_inventory import (
    ControlInputBiasGap,
    UnconnectedControlInput,
)
from kicad_tooling.hwrepo.design_lint import fingerprint
from kicad_tooling.hwrepo.design_lint_control_candidate_evidence import ControlCandidate
from kicad_tooling.hwrepo.design_lint_control_candidates import scan_control_candidates
from kicad_tooling.hwrepo.design_lint_control_inputs import ControlCandidateInputs
from kicad_tooling.hwrepo.design_lint_open_output_bias_candidates import (
    OpenOutputBiasCandidateInputs,
    scan_open_output_bias_candidates,
)
from kicad_tooling.hwrepo.design_lint_open_output_candidate_evidence import (
    OpenOutputBiasCandidate,
)
from kicad_tooling.hwrepo.design_lint_types import Candidate
from kicad_tooling.hwrepo.netlist_contract_models import ComponentContract, NetlistContract
from kicad_tooling.hwrepo.open_drain_heuristics import OpenOutputBiasGap
from tests.design_lint_fixtures import control_input_pins

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.power_lint]


def _scan(observed: NetlistContract) -> tuple[ControlCandidate, ...]:
    result = scan_control_candidates(ControlCandidateInputs.from_legacy_arguments(observed, None))
    return tuple(item for item in result.candidates if isinstance(item, ControlCandidate))


def _assert_fingerprint_matches_public_candidate(candidate: ControlCandidate) -> None:
    public_candidate = Candidate(
        rule_id=candidate.rule_id,
        subject=candidate.subject,
        message=candidate.message,
        evidence=candidate.evidence,
    )
    assert fingerprint(candidate) == fingerprint(public_candidate)


def test_unconnected_control_candidate_retains_inventory_record() -> None:
    observed = control_input_pins()
    candidate = next(
        item
        for item in _scan(observed)
        if item.rule_id == "control.unconnected_control_input" and item.subject.startswith("U1.1:")
    )

    assert candidate.source_evidence == UnconnectedControlInput(
        pin="U1.1",
        function="~{RESET}",
        family="reset",
        electrical_type="input",
        observed=observed,
    )
    assert candidate.evidence == {
        "U1.1": (),
        "function": ("~{RESET}",),
        "family": ("reset",),
        "electrical_type": ("input",),
    }
    _assert_fingerprint_matches_public_candidate(candidate)


def test_connected_control_candidate_retains_bias_gap_record() -> None:
    candidate = next(
        item
        for item in _scan(control_input_pins(connected=True, visible_bias=False))
        if item.rule_id == "control.connected_control_input_without_visible_bias"
        and item.evidence["net"] == ("RESET_LINE",)
    )

    assert isinstance(candidate.source_evidence, ControlInputBiasGap)
    assert candidate.source_evidence.net == "RESET_LINE"
    assert candidate.source_evidence.observed is not None
    assert candidate.evidence == {
        "net": ("RESET_LINE",),
        "control_inputs": (
            "U1.1: ~{RESET} (reset, input)",
            "U1.10: IOEXP_RST_N (reset, input)",
            "U1.13: PERST (reset, input)",
            "U1.8: RST# (reset, input)",
        ),
        "output_capable_peers": (),
    }
    _assert_fingerprint_matches_public_candidate(candidate)


def test_open_output_capability_retains_heuristic_gap_record() -> None:
    observed = NetlistContract(
        components={
            "U1": ComponentContract(value="Synthetic open output", footprint=""),
            "U2": ComponentContract(value="Synthetic input", footprint=""),
        },
        nets={"ALERT_N": ("U1.1", "U2.1"), "+3V3": (), "GND": ()},
        pin_functions={"U1.1": "ALERT_N", "U2.1": "ALERT_N"},
        pin_electrical_types={"U1.1": "open_collector", "U2.1": "input"},
    )
    candidate = scan_open_output_bias_candidates(
        OpenOutputBiasCandidateInputs(observed=observed, netlist_sha256=None)
    )[0]

    assert isinstance(candidate, OpenOutputBiasCandidate)
    assert candidate.source_evidence == OpenOutputBiasGap(
        net="ALERT_N",
        bias="pull_up",
        output_pins=("U1.1",),
        input_pins=("U2.1",),
        visible_resistors=(),
        observed=observed,
    )
    assert candidate.evidence == {
        "net": ("ALERT_N",),
        "expected_bias": ("pull-up to a recognized positive rail",),
        "open_output_pins": ("U1.1",),
        "input_pins": ("U2.1",),
        "visible_resistors_on_signal_net": (),
    }
    _assert_fingerprint_matches_public_candidate(candidate)


def test_open_output_candidate_rejects_a_drifted_report_projection() -> None:
    source = OpenOutputBiasGap(
        net="ALERT_N",
        bias="pull_up",
        output_pins=("U1.1",),
        input_pins=("U2.1",),
        visible_resistors=(),
        observed=NetlistContract(
            components={
                "U1": ComponentContract(value="Synthetic open output", footprint=""),
                "U2": ComponentContract(value="Synthetic input", footprint=""),
            },
            nets={"ALERT_N": ("U1.1", "U2.1")},
            pin_functions={"U1.1": "ALERT_N", "U2.1": "ALERT_N"},
            pin_electrical_types={"U1.1": "open_collector", "U2.1": "input"},
        ),
    )
    with pytest.raises(ValueError, match="typed source projection"):
        OpenOutputBiasCandidate(
            rule_id="signal.open_collector_input_without_visible_bias",
            subject="ALERT_N",
            message="review",
            evidence={"net": ("OTHER",)},
            source_evidence=source,
        )


def test_control_candidates_retain_the_prepared_source_and_digest() -> None:
    observed = control_input_pins()
    digest = "a" * 64
    result = scan_control_candidates(
        ControlCandidateInputs.from_legacy_arguments(
            observed,
            None,
            netlist_sha256=digest,
        )
    )
    candidates = tuple(item for item in result.candidates if isinstance(item, ControlCandidate))

    assert candidates
    assert all(item.source_evidence.observed is observed for item in candidates)
    assert all(item.source_evidence.netlist_sha256 == digest for item in candidates)


@pytest.mark.architecture
def test_control_candidate_source_owners_retain_the_theme_netlist_identity() -> None:
    root = Path(__file__).resolve().parents[1] / "kicad_tooling" / "hwrepo"
    model_paths = (
        (root / "control_input_inventory.py", {"UnconnectedControlInput", "ControlInputBiasGap"}),
        (root / "open_drain_heuristics.py", {"OpenOutputBiasGap"}),
    )
    for path, class_names in model_paths:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        for class_name in class_names:
            owner = next(
                node
                for node in tree.body
                if isinstance(node, ast.ClassDef) and node.name == class_name
            )
            fields = {
                node.target.id: ast.unparse(node.annotation)
                for node in owner.body
                if isinstance(node, ast.AnnAssign)
                and isinstance(node.target, ast.Name)
                and node.annotation is not None
            }
            assert fields["observed"] == "NetlistContract"
            assert fields["netlist_sha256"] == "Digest | None"

    inputs_tree = ast.parse((root / "design_lint_control_inputs.py").read_text(encoding="utf-8"))
    theme_inputs = next(
        node
        for node in inputs_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "ControlCandidateInputs"
    )
    assert any(
        isinstance(node, ast.AnnAssign)
        and isinstance(node.target, ast.Name)
        and node.target.id == "netlist_sha256"
        for node in theme_inputs.body
    )

    candidate_inputs_tree = ast.parse(
        (root / "design_lint_candidate_inputs.py").read_text(encoding="utf-8")
    )
    validator = next(
        node
        for node in candidate_inputs_tree.body
        if isinstance(node, ast.ClassDef) and node.name == "DesignLintCandidateInputs"
    )
    post_init = next(
        node
        for node in validator.body
        if isinstance(node, ast.FunctionDef) and node.name == "__post_init__"
    )
    assert any(
        isinstance(node, ast.Compare)
        and ast.unparse(node) == "self.control.netlist_sha256 != self.netlist_sha256"
        for node in ast.walk(post_init)
    )
