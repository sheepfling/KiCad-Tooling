"""Catalog reachability cases for open-drain voltage reviews."""

from __future__ import annotations

from kicad_tooling.hwrepo.design_lint import candidates
from tests.design_lint_fixtures.open_drain_control_voltage import (
    open_drain_control_voltage_netlist,
)


def open_drain_voltage_rule_ids() -> set[str]:
    """Return rules reached by synthetic control and alert links."""
    return {
        finding.rule_id
        for receiver_function, signal_net in (
            ("RESET_N", "RESET_SIGNAL"),
            ("ALERT_N", "ALERT_SIGNAL"),
        )
        for finding in candidates(
            open_drain_control_voltage_netlist(
                receiver_function=receiver_function,
                signal_net=signal_net,
            )
        )
    }
