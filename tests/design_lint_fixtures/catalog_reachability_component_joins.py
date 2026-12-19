"""Synthetic component join and relay reachability cases."""

from kicad_tooling.hwrepo.design_lint import candidates
from tests.design_lint_fixtures.optocoupler_join import optocoupler_netlist
from tests.design_lint_fixtures.power_input_output import power_input_output_netlist
from tests.design_lint_fixtures.power_output_groups import (
    power_output_netlist,
    supply_signal_netlist,
)
from tests.design_lint_fixtures.relay_coil import relay_coil_netlist
from tests.design_lint_fixtures.relay_contacts import relay_contact_netlist
from tests.design_lint_fixtures.relay_diode import relay_diode_netlist


def component_join_rule_ids() -> set[str]:
    """Exercise native-connectivity predicates using independent synthetic cases."""
    return {
        item.rule_id
        for source in (
            optocoupler_netlist(),
            power_input_output_netlist(),
            power_output_netlist(),
            supply_signal_netlist(),
            relay_coil_netlist(),
            relay_contact_netlist(),
            relay_diode_netlist(),
        )
        for item in candidates(source)
    }
