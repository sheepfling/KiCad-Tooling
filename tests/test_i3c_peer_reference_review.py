"""Synthetic fault, control, coverage, and policy cases for I3C peer review."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_candidate_aggregation import candidates
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from tests.i3c_peer_reference_support import i3c_peer_netlist
from tests.reference_pin_role_support import with_unspecified_reference_pins

RULE_ID = "bus.i3c_peer_reference_review"


@pytest.mark.parametrize("reverse", (False, True))
def test_duplicate_native_line_function_cannot_establish_peer_review(reverse: bool) -> None:
    source = i3c_peer_netlist()
    functions = dict(source.pin_functions)
    functions["u1.1"] = functions["U1.1"]
    if reverse:
        functions = dict(reversed(tuple(functions.items())))
    assert _rule_candidates(source)
    assert not _rule_candidates(source.model_copy(update={"pin_functions": functions}))


@pytest.mark.parametrize("pin", ("U1.1", "U1.2", "U1.3"))
def test_contradictory_open_pin_cannot_establish_peer_review(pin: str) -> None:
    source = i3c_peer_netlist()
    assert _rule_candidates(source)
    assert not _rule_candidates(source.model_copy(update={"unconnected_nets": {"open": (pin,)}}))


pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.return_path_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _rule_candidates(netlist):
    return tuple(item for item in candidates(netlist) if item.rule_id == RULE_ID)


def _report(source, policy: DesignLintPolicy | None = None):
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-i3c-peer-reference",
        observed=source,
        netlist_sha256="d" * 64,
    )
    return evaluate(coach.project_id, coach, policy or DesignLintPolicy())


def test_shared_i3c_bus_with_split_references_emits_exact_review() -> None:
    (finding,) = _rule_candidates(i3c_peer_netlist())

    assert finding.subject == "SDA I3C_SDA / SCL I3C_SCL: U1, U2"
    assert "does not require common grounding" in finding.message
    assert finding.evidence["participants"] == ("U1", "U2")
    assert finding.evidence["reference_assignments"] == (
        "U1: U1.1 on I3C_SDA; U1.2 on I3C_SCL; U1.3 on GND_A",
        "U2: U2.1 on I3C_SDA; U2.2 on I3C_SCL; U2.3 on GND_B",
    )


def test_common_reference_and_distinct_signal_pairs_are_valid_controls() -> None:
    assert not _rule_candidates(i3c_peer_netlist(reference_nets={"U1": "GND", "U2": "GND"}))
    assert not _rule_candidates(
        i3c_peer_netlist(
            signal_nets={"U1": ("I3C_A_SDA", "I3C_A_SCL"), "U2": ("I3C_B_SDA", "I3C_B_SCL")}
        )
    )


def test_split_group_stays_reviewable_with_an_incomplete_peer() -> None:
    source = i3c_peer_netlist(
        reference_nets={"U1": "GND_A", "U2": "GND_B", "U3": "GND_C"},
        incomplete_reference_types=("U3",),
    )
    (finding,) = _rule_candidates(source)
    assert finding.evidence["participants"] == ("U1", "U2", "U3")
    assert finding.evidence["incomplete_reference_evidence"] == ("U3",)


def test_unrecognized_or_ambiguous_i3c_pin_evidence_is_not_guessed() -> None:
    source = i3c_peer_netlist()
    functions = dict(source.pin_functions)
    functions["U2.1"] = "DATA"
    assert not _rule_candidates(source.model_copy(update={"pin_functions": functions}))

    functions = dict(source.pin_functions)
    functions["U2.4"] = "I3C_SDA"
    assert not _rule_candidates(source.model_copy(update={"pin_functions": functions}))

    functions = dict(source.pin_functions)
    functions["U2.1"] = "I3C1_SDA"
    assert not _rule_candidates(source.model_copy(update={"pin_functions": functions}))

    functions = dict(source.pin_functions)
    functions["U2.3"] = "I3C1_SDA"
    functions["U2.4"] = "I3C1_SCL"
    assert not _rule_candidates(source.model_copy(update={"pin_functions": functions}))


@pytest.mark.parametrize(
    ("function", "expected"),
    (("VSS", True), ("VSS1", True), ("GPIO", False), ("SHIELD", False), ("CHASSIS", False)),
)
def test_only_explicit_return_like_pins_support_split_reference_review(
    function: str, expected: bool
) -> None:
    source = with_unspecified_reference_pins(
        i3c_peer_netlist(), ("U1.3", "U2.3"), function=function
    )
    assert bool(_rule_candidates(source)) is expected


def test_dnp_peers_and_shield_assignments_do_not_create_reference_evidence() -> None:
    assert not _rule_candidates(i3c_peer_netlist(dnp=("U2",)))
    assert not _rule_candidates(
        i3c_peer_netlist(
            reference_nets={"U1": "GND", "U2": "GND"},
            shield_nets={"U1": "CHASSIS_A", "U2": "CHASSIS_B"},
        )
    )


def test_component_peer_review_suppresses_duplicate_i3c_reference_prompt() -> None:
    source = i3c_peer_netlist(symbols={"U1": "Synthetic:I3cPeer", "U2": "Synthetic:I3cPeer"})
    found = candidates(source)
    assert not _rule_candidates(source)
    assert any(item.rule_id == "component.peer_power_pin_assignment_divergence" for item in found)


def test_coverage_binds_shared_bus_state_and_resolves_suppressed_candidates() -> None:
    report = _report(i3c_peer_netlist())
    coverage = report.i3c_peer_reference_coverage
    assert coverage is not None
    assert coverage.netlist_sha256 == "d" * 64
    assert (coverage.shared_bus_count, coverage.candidate_group_count) == (1, 1)
    assert coverage.entries[0].disposition == "SPLIT_REFERENCE_REVIEW"

    covered = _report(
        i3c_peer_netlist(symbols={"U1": "Synthetic:I3cPeer", "U2": "Synthetic:I3cPeer"})
    ).i3c_peer_reference_coverage
    assert covered is not None
    assert covered.candidate_group_count == 0
    assert covered.component_peer_covered_bus_count == 1
    assert covered.entries[0].disposition == "COMPONENT_PEER_REVIEW_COVERS"


def test_project_override_and_exact_ignore_change_disposition_not_detection() -> None:
    source = i3c_peer_netlist()
    baseline = _report(source)
    original = next(item for item in baseline.findings if item.rule_id == RULE_ID)
    disabled = _report(
        source,
        DesignLintPolicy(
            rules=(DesignLintRuleOverride(rule_id=RULE_ID, mode="off", reason="reviewed"),)
        ),
    )
    disabled_finding = next(item for item in disabled.findings if item.rule_id == RULE_ID)
    assert (disabled_finding.subject, disabled_finding.evidence) == (
        original.subject,
        original.evidence,
    )
    assert (disabled_finding.mode, disabled_finding.disposition) == ("off", "RULE_OFF")
    assert disabled.i3c_peer_reference_coverage is not None
    assert disabled.i3c_peer_reference_coverage.mode == "off"

    ignored = _report(
        source,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=original.fingerprint,
                    reason="reviewed exception",
                ),
            )
        ),
    )
    ignored_finding = next(item for item in ignored.findings if item.rule_id == RULE_ID)
    assert (ignored_finding.subject, ignored_finding.evidence) == (
        original.subject,
        original.evidence,
    )
    assert (ignored_finding.mode, ignored_finding.disposition) == ("review", "IGNORED")


def test_split_reference_candidate_is_stable_under_mapping_order() -> None:
    source = i3c_peer_netlist()
    reordered = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "component_pin_numbers": dict(reversed(tuple(source.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(source.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(source.pin_electrical_types.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
        }
    )
    (original,) = _rule_candidates(source)
    (repeat,) = _rule_candidates(reordered)
    assert (repeat.subject, repeat.evidence) == (original.subject, original.evidence)
