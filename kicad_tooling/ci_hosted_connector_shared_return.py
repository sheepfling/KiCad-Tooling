"""Check authored shared-return requirements against native connector exports."""

from __future__ import annotations

from .hwrepo.connector_coverage_models import ConnectorCoverageReport
from .hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from .hwrepo.contract_coach_models import ContractCoachReport
from .hwrepo.design_lint import evaluate
from .hwrepo.models import DesignLintPolicy


def verify_shared_return_export(
    coach: ContractCoachReport, coverage: ConnectorCoverageReport, *, split: bool
) -> None:
    """Assert the opt-in group using independently mapped native pin evidence."""
    policy = DesignLintPolicy(
        connector_return_distribution_map=ConnectorReturnDistributionMap(
            requirements=(
                ConnectorReturnDistributionRequirement(
                    id="synthetic-shared-return",
                    interface_id="synthetic-db9",
                    minimum_signal_pin_count=1,
                    maximum_signal_to_return_ratio=4,
                    minimum_connected_return_pins=2,
                    require_common_return_net=True,
                    require_shared_return_net=True,
                    expected_shared_connectors=("J1", "J2", "J3", "J4"),
                    basis="Synthetic native connector group requires a common return",
                ),
            )
        )
    )
    report = evaluate(coach.project_id, coach, policy, connector_coverage=coverage)
    entries = report.connector_return_distribution.entries
    if len(entries) != 4 or any(
        entry.status != ("OUT_OF_RANGE" if split else "COMPLETE") for entry in entries
    ):
        raise ValueError("Native shared-return group did not match the synthetic requirement")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    if len(findings) != (4 if split else 0):
        raise ValueError("Native shared-return group produced unexpected findings")
    if any(entry.return_peer_connectors != ("J1", "J2", "J3", "J4") for entry in entries):
        raise ValueError("Native shared-return group lost connector evidence")


def verify_required_return_export(
    coach: ContractCoachReport, coverage: ConnectorCoverageReport, *, split: bool
) -> None:
    """Check exact return assignments on the native DB9 control and fault."""
    policy = DesignLintPolicy(
        connector_return_distribution_map=ConnectorReturnDistributionMap(
            requirements=(
                ConnectorReturnDistributionRequirement(
                    id="synthetic-exact-return",
                    interface_id="synthetic-db9",
                    minimum_signal_pin_count=1,
                    maximum_signal_to_return_ratio=4,
                    required_return_pin_nets={"7": "NET_COMMON", "9": "NET_COMMON"},
                    basis="Synthetic reviewed DB9 return pinout requires a common net",
                ),
            )
        )
    )
    report = evaluate(coach.project_id, coach, policy, connector_coverage=coverage)
    entries = report.connector_return_distribution.entries
    if len(entries) != 4 or any(
        entry.status != ("OUT_OF_RANGE" if split else "COMPLETE") for entry in entries
    ):
        raise ValueError("Native exact return assignments did not match the reviewed pinout")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    if len(findings) != (4 if split else 0):
        raise ValueError("Native exact return assignments produced unexpected findings")
    for entry in entries:
        if set(entry.required_return_observed_nets) != {"7", "9"}:
            raise ValueError("Native exact return assignments lost pin evidence")
        if len(entry.return_pin_net_mismatches) != (2 if split else 0):
            raise ValueError("Native exact return assignments lost mismatch evidence")
