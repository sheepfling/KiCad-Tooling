"""Validate CAN termination requirement coverage from exact native exports."""

from __future__ import annotations

import json

from .ci_hosted_support import HostedLog
from .hwrepo.can_termination_contract_coverage import can_termination_contract_coverage_candidates
from .hwrepo.can_termination_coverage_models import CanTerminationContractCoverageContext
from .hwrepo.can_termination_heuristics import recognized_can_signal_pairs
from .hwrepo.can_termination_models import (
    CanTerminationAnalysis,
    CanTerminationBusRequirement,
    CanTerminationEndpointRequirement,
    CanTerminationResistorRequirement,
)
from .hwrepo.netlist_contract_models import NetlistContract
from .hwrepo.resistor_paths import direct_resistors


def _exact_can_coverage(
    observed: NetlistContract,
    netlist_sha256: str,
) -> CanTerminationAnalysis:
    """Build an exact synthetic project decision from a native fault/control export."""
    (bus,) = recognized_can_signal_pairs(observed)
    terminations = tuple(
        item
        for item in direct_resistors(observed)
        if {item.first_net, item.second_net} == {bus.high_net, bus.low_net}
        and 108 <= item.resistance_ohms <= 132
    )
    if not terminations:
        raise ValueError("Exact CAN coverage control requires a visible local termination")
    return CanTerminationAnalysis(
        basis=f"Synthetic native fixture {netlist_sha256}",
        buses=(
            CanTerminationBusRequirement(
                id="fixture-bus",
                basis="Exact native CANH/CANL pins and nets",
                high_net=bus.high_net,
                low_net=bus.low_net,
                high_pins=bus.high_pins,
                low_pins=bus.low_pins,
                endpoints=tuple(
                    CanTerminationEndpointRequirement(
                        id=f"local-{index}",
                        basis="Synthetic visible local endpoint",
                        topology="direct",
                        resistors=(
                            CanTerminationResistorRequirement(
                                reference=item.reference,
                                first_net=item.first_net,
                                second_net=item.second_net,
                                minimum_ohms=108,
                                maximum_ohms=132,
                            ),
                        ),
                    )
                    for index, item in enumerate(terminations, start=1)
                ),
            ),
        ),
    )


def can_termination_contract_coverage_fixture_case(
    *,
    project: str,
    kicad_version: str,
    image: str,
    case: str,
    observed: NetlistContract,
    source_sha256: str,
    normalized_netlist_sha256: str,
    repeat_normalized_netlist_sha256: str,
    command_receipt: str,
    log: HostedLog,
) -> None:
    """Check absent, exact, and not-applicable contract states for one native case."""
    unconfigured = CanTerminationContractCoverageContext(
        status="NOT_CONFIGURED",
        netlist_sha256=normalized_netlist_sha256,
    )
    findings = can_termination_contract_coverage_candidates(observed, unconfigured)
    expected = 0 if case == "missing" else 1
    exact_findings = ()
    if case != "missing":
        exact = CanTerminationContractCoverageContext(
            status="REQUIRED",
            source_path="tests/electrical.json",
            source_sha256=source_sha256,
            netlist_sha256=normalized_netlist_sha256,
            analysis=_exact_can_coverage(observed, normalized_netlist_sha256),
        )
        exact_findings = can_termination_contract_coverage_candidates(observed, exact)
    not_applicable = CanTerminationContractCoverageContext(
        status="NOT_APPLICABLE",
        source_path="tests/electrical.json",
        source_sha256=source_sha256,
        netlist_sha256=normalized_netlist_sha256,
        decision_reason="Synthetic control records an external topology.",
    )
    not_applicable_findings = can_termination_contract_coverage_candidates(
        observed,
        not_applicable,
    )
    if (
        len(findings) != expected
        or exact_findings
        or not_applicable_findings
        or normalized_netlist_sha256 != repeat_normalized_netlist_sha256
    ):
        log.event(
            f"can-termination-contract-coverage-fixture/{case}",
            "FAIL",
            project=project,
            kicad_version=kicad_version,
            image=image,
            source_sha256=source_sha256,
            normalized_netlist_sha256=normalized_netlist_sha256,
            repeat_normalized_netlist_sha256=repeat_normalized_netlist_sha256,
            missing_contract_findings=len(findings),
            expected_missing_contract_findings=expected,
            exact_contract_findings=len(exact_findings),
            not_applicable_findings=len(not_applicable_findings),
            command_receipt=command_receipt,
        )
        raise ValueError(
            f"Native CAN {case} contract-coverage prompt/control counts were unexpected"
        )
    log.event(
        f"can-termination-contract-coverage-fixture/{case}",
        "PASS",
        project=project,
        kicad_version=kicad_version,
        image=image,
        source_sha256=source_sha256,
        normalized_netlist_sha256=normalized_netlist_sha256,
        repeat_normalized_netlist_sha256=repeat_normalized_netlist_sha256,
        missing_contract_findings=len(findings),
        exact_contract_findings=len(exact_findings),
        not_applicable_findings=len(not_applicable_findings),
        evidence=json.dumps(dict(findings[0].evidence), sort_keys=True) if findings else "none",
        repeatable="true",
        command_receipt=command_receipt,
    )
