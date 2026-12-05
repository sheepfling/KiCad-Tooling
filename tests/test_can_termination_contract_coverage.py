"""Review coverage of visible CAN termination against project-authored topology."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.can_termination_contract_coverage import (
    can_termination_contract_coverage_candidates,
)
from kicad_tooling.hwrepo.can_termination_coverage_models import (
    CanTerminationContractCoverageContext,
)
from kicad_tooling.hwrepo.can_termination_heuristics import recognized_can_signal_pairs
from kicad_tooling.hwrepo.can_termination_models import (
    CanTerminationAnalysis,
    CanTerminationBusRequirement,
    CanTerminationEndpointRequirement,
    CanTerminationResistorRequirement,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.design_lint_fixtures import can_netlist, can_peer_netlist, coach

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="bus.can_termination_contract_coverage"),
]

RULE_ID = "bus.can_termination_contract_coverage"
NETLIST_SHA256 = "a" * 64
CONTRACT_PATH = "projects/synthetic-can/tests/electrical.json"
CONTRACT_SHA256 = "b" * 64


def _coverage(
    status: str = "NOT_CONFIGURED",
    analysis: CanTerminationAnalysis | None = None,
    *,
    reason: str | None = None,
) -> CanTerminationContractCoverageContext:
    has_source = status != "NOT_CONFIGURED"
    return CanTerminationContractCoverageContext(
        status=status,
        source_path=CONTRACT_PATH if has_source else None,
        source_sha256=CONTRACT_SHA256 if has_source else None,
        netlist_sha256=NETLIST_SHA256,
        analysis=analysis,
        decision_reason=reason,
    )


def _exact_analysis(
    observed: NetlistContract,
    *,
    omit_high_pin: bool = False,
    reverse_bus_roles: bool = False,
) -> CanTerminationAnalysis:
    (bus,) = recognized_can_signal_pairs(observed)
    resistor = "R1"
    high_net, low_net = (
        (bus.low_net, bus.high_net)
        if reverse_bus_roles
        else (
            bus.high_net,
            bus.low_net,
        )
    )
    high_pins = bus.high_pins[1:] if omit_high_pin else bus.high_pins
    return CanTerminationAnalysis(
        basis="Synthetic reviewed CAN topology",
        buses=(
            CanTerminationBusRequirement(
                id="synthetic-bus",
                basis="Synthetic source-bound endpoint assignment",
                high_net=high_net,
                low_net=low_net,
                high_pins=high_pins,
                low_pins=bus.low_pins,
                endpoints=(
                    CanTerminationEndpointRequirement(
                        id="local",
                        basis="Synthetic local direct terminator",
                        topology="direct",
                        resistors=(
                            CanTerminationResistorRequirement(
                                reference=resistor,
                                first_net=bus.high_net,
                                second_net=bus.low_net,
                                minimum_ohms=108,
                                maximum_ohms=132,
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )


def _findings(observed: NetlistContract, coverage: CanTerminationContractCoverageContext):
    return can_termination_contract_coverage_candidates(observed, coverage)


def test_visible_local_termination_prompts_for_missing_or_incomplete_bus_contract() -> None:
    observed = can_peer_netlist()
    (finding,) = _findings(observed, _coverage())
    assert finding.rule_id == RULE_ID
    assert finding.subject == ("CANH NET_A / CANL NET_B: termination requirement coverage")
    assert finding.evidence == {
        "ordered_bus_nets": ("CANH=NET_A", "CANL=NET_B"),
        "endpoint_pins": ("U1.1", "U2.1", "U3.1", "U1.2", "U2.2", "U3.2"),
        "visible_terminations": ("R1=120 Ω",),
        "electrical_requirements_status": ("NOT_CONFIGURED",),
        "electrical_requirements_path": ("not-configured",),
        "electrical_requirements_sha256": ("not-available",),
        "electrical_requirements_decision": ("none",),
        "native_netlist_sha256": (NETLIST_SHA256,),
    }
    assert "no CAN termination requirements are configured" in finding.message
    assert "does not identify physical bus ends" in finding.message

    pending = _coverage("PENDING", reason="Review remote bus-end termination.")
    (pending_finding,) = _findings(observed, pending)
    assert pending_finding.evidence["electrical_requirements_status"] == ("PENDING",)
    assert "Review remote bus-end termination." in pending_finding.message

    partial = _coverage("REQUIRED", _exact_analysis(observed, omit_high_pin=True))
    (partial_finding,) = _findings(observed, partial)
    assert partial_finding.evidence["electrical_requirements_sha256"] == (CONTRACT_SHA256,)
    assert partial_finding.evidence["electrical_requirements_path"] == (CONTRACT_PATH,)
    assert "do not uniquely cover" in partial_finding.message


def test_exact_pin_complete_contract_and_not_applicable_suppress_coverage() -> None:
    observed = can_peer_netlist()
    exact = _coverage("REQUIRED", _exact_analysis(observed))
    assert not _findings(observed, exact)

    reversed_roles = _coverage("REQUIRED", _exact_analysis(observed, reverse_bus_roles=True))
    assert len(_findings(observed, reversed_roles)) == 1

    not_applicable = _coverage(
        "NOT_APPLICABLE", reason="This project uses an external termination module."
    )
    assert not _findings(observed, not_applicable)

    blocked = _coverage("BLOCKED")
    assert not _findings(observed, blocked)


def test_only_visible_fitted_direct_resistors_in_the_review_window_apply() -> None:
    coverage = _coverage()
    assert not _findings(can_netlist(), coverage)
    for value in ("108R", "132R"):
        assert _findings(can_netlist(value), coverage)
    for value in ("107R", "133R"):
        assert not _findings(can_netlist(value), coverage)

    unfitted = can_peer_netlist().model_copy(update={"dnp_components": ("R1",)})
    assert not _findings(unfitted, coverage)


def test_candidate_is_order_stable_and_disappears_after_exact_contract() -> None:
    observed = can_peer_netlist()
    coverage = _coverage()
    (finding,) = _findings(observed, coverage)
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
        }
    )
    (reordered_finding,) = _findings(reordered, coverage)
    assert (fingerprint(reordered_finding), reordered_finding.evidence) == (
        fingerprint(finding),
        finding.evidence,
    )
    assert not _findings(observed, _coverage("REQUIRED", _exact_analysis(observed)))


def test_project_policy_can_block_or_disable_the_coverage_prompt() -> None:
    observed = can_peer_netlist()
    coverage = _coverage()
    for mode, expected in (("block", "FAIL"), ("off", "PASS")):
        report = evaluate(
            "synthetic-can-coverage",
            coach(observed),
            DesignLintPolicy(
                rules=(
                    DesignLintRuleOverride(
                        rule_id=RULE_ID,
                        mode=mode,
                        reason="Synthetic project policy check",
                    ),
                )
            ),
            can_termination_coverage=coverage,
        )
        (finding,) = tuple(item for item in report.findings if item.rule_id == RULE_ID)
        assert finding.mode == mode
        assert report.status == (expected if mode == "block" else "REVIEW")


def test_non_resistor_reference_remains_outside_this_heuristic() -> None:
    source = can_netlist("120R")
    components = dict(source.components)
    components["X1"] = components.pop("R1")
    symbols = dict(source.component_symbols)
    symbols["X1"] = symbols.pop("R1")
    nets = {
        name: tuple(pin.replace("R1.", "X1.") for pin in pins) for name, pins in source.nets.items()
    }
    functions = {
        pin.replace("R1.", "X1."): function for pin, function in source.pin_functions.items()
    }
    observed = source.model_copy(
        update={
            "components": components,
            "component_symbols": symbols,
            "nets": nets,
            "pin_functions": functions,
        }
    )
    assert not _findings(observed, _coverage())


def test_coverage_context_requires_source_bound_reasoned_states() -> None:
    with pytest.raises(ValueError, match="path and hash"):
        CanTerminationContractCoverageContext(
            status="NOT_CONFIGURED",
            source_path=CONTRACT_PATH,
            netlist_sha256=NETLIST_SHA256,
        )
