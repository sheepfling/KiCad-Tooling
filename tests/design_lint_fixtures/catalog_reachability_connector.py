"""Synthetic connector cases for active-rule reachability."""

from __future__ import annotations

import tests.connector_footprint_peer_support as footprint_peer_support
import tests.design_lint_fixtures as lint_fixtures
from kicad_tooling.hwrepo.design_lint import candidates
from tests.connector_footprint_peer_pin_function_metadata_support import metadata_peer_netlist
from tests.connector_peer_pin_inventory_variance_support import inventory_variance_netlist
from tests.design_lint_fixtures.connector_footprint_named_power_input_unanchored_open import (
    unanchored_named_power_input_open_netlist,
)
from tests.design_lint_fixtures.connector_footprint_named_power_output_unanchored_open import (
    unanchored_named_power_output_open_netlist,
)
from tests.design_lint_fixtures.connector_footprint_named_return_divergence import (
    named_return_divergence_netlist,
)
from tests.design_lint_fixtures.connector_footprint_named_signal_unanchored_open import (
    unanchored_named_signal_open_netlist,
)
from tests.design_lint_fixtures.connector_mapped_signal_sharing import (
    signal_sharing_coverage,
    signal_sharing_netlist,
)
from tests.design_lint_fixtures.connector_named_power_aliases import (
    named_connector_power_alias_netlist,
)
from tests.design_lint_fixtures.connector_peer_pin_all_open import generic_open_peer_netlist
from tests.design_lint_fixtures.connector_power_cases import named_connector_power_pin_cases


def connector_peer_rule_ids() -> set[str]:
    """Reach catalogued connector peer, alias, and open-contact rules."""
    sources = (
        lint_fixtures.peer_connector_pin_assignments(),
        *footprint_peer_support.peer_pin_reachability_netlists(),
        named_connector_power_alias_netlist(),
        named_connector_power_alias_netlist(assignments=(None, None)),
        named_connector_power_alias_netlist(
            target_functions=("BIAS_OUT", "BIAS_OUT"),
            target_types=("power_out", "power_out"),
        ),
        named_connector_power_alias_netlist(
            assignments=(None, None),
            target_functions=("BIAS_OUT", "BIAS_OUT"),
            target_types=("power_out", "power_out"),
        ),
        named_connector_power_alias_netlist(
            assignments=("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B"),
            target_functions=("BIAS_OUT", "BIAS_OUT"),
            target_types=("power_out", "power_out"),
        ),
        named_connector_power_alias_netlist(
            assignments=("SYNTHETIC_RAIL_A", "SYNTHETIC_RAIL_B"),
            target_functions=("BIAS_IN", "BIAS_IN"),
            target_types=("power_in", "power_in"),
        ),
        footprint_peer_support.peer_netlist(
            assignments=(
                ("REFERENCE_A", "REFERENCE_B"),
                ("SOURCE_DOMAIN_ALPHA", "SOURCE_DOMAIN_BETA"),
            ),
            functions=("AUX_REF", "BIAS_IN"),
            electrical_types=("passive", "power_in"),
        ),
        footprint_peer_support.peer_netlist(
            assignments=(
                ("REFERENCE_A", "REFERENCE_B"),
                ("OUTPUT_ALPHA", "OUTPUT_BETA"),
            ),
            functions=("AUX_REF", "BIAS_OUT"),
            electrical_types=("passive", "power_out"),
        ),
        metadata_peer_netlist(),
        metadata_peer_netlist(
            generic_peer="J2",
            assignments=(("GND", "GND"), ("+5V", None)),
            named_functions=("VCC", "Pin_2"),
            target_types=("power_in", "passive"),
        ),
        metadata_peer_netlist(
            generic_peer="J2",
            assignments=(("GND_A", "GND_B"), ("+5V", None)),
            named_functions=("VCC", "Pin_2"),
            target_types=("power_in", "passive"),
        ),
        named_return_divergence_netlist(),
        named_connector_power_pin_cases()["unconnected-named-return-fault"],
        footprint_peer_support.named_passive_contact_open_netlist(function="SIGNAL_GND"),
        footprint_peer_support.named_passive_contact_open_netlist(
            function="SIGNAL_GND", target_assignments=(None, None)
        ),
        footprint_peer_support.named_passive_contact_open_netlist(
            function="SIGNAL_GND", anchor_assignments=("ANCHOR_A", "ANCHOR_B")
        ),
        footprint_peer_support.named_passive_contact_open_netlist(
            function="SIGNAL_GND",
            target_assignments=(None, None),
            anchor_assignments=("ANCHOR_A", "ANCHOR_B"),
        ),
        generic_open_peer_netlist(),
        inventory_variance_netlist(),
        lint_fixtures.peer_connector_pin_assignments(("PORT_A", "PORT_B")),
        lint_fixtures.multiconductor_connector(return_named=False),
        unanchored_named_power_input_open_netlist(),
        unanchored_named_power_output_open_netlist(),
        unanchored_named_signal_open_netlist(),
        generic_open_peer_netlist(anchor_nets=("+5V", "+3V3", "1V8")),
    )
    return {item.rule_id for source in sources for item in candidates(source)}


def mapped_named_supply_rule_ids() -> set[str]:
    """Reach the named supply split rule with an independent synthetic map."""
    source = signal_sharing_netlist(
        first_net="SUPPLY_A",
        second_net="SUPPLY_B",
        first_function="VIN_A",
        second_function="VIN_B",
    )
    coverage = signal_sharing_coverage(
        source, roles=("supply", "supply"), voltage_domains=("external-5v", "external-5v")
    )
    return {item.rule_id for item in candidates(source, connector_coverage=coverage)}


def mapped_named_return_rule_ids() -> set[str]:
    """Reach the named return split rule with an independent synthetic map."""
    source = signal_sharing_netlist(
        first_net="RETURN_A",
        second_net="RETURN_B",
        first_function="RETURN_A",
        second_function="RETURN_B",
    )
    coverage = signal_sharing_coverage(
        source, roles=("return", "return"), voltage_domains=("signal-return", "signal-return")
    )
    return {item.rule_id for item in candidates(source, connector_coverage=coverage)}


def mapped_cross_return_rule_ids() -> set[str]:
    """Reach the cross-connector mapped return rule."""
    from tests.design_lint_fixtures.mapped_cross_return import (
        cross_return_coverage,
        cross_return_source,
    )

    source = cross_return_source()
    return {
        item.rule_id
        for item in candidates(source, connector_coverage=cross_return_coverage(source))
    }


def mapped_cross_supply_rule_ids() -> set[str]:
    """Reach the cross-connector mapped return rule."""
    from tests.design_lint_fixtures.mapped_cross_supply import (
        cross_supply_coverage,
        cross_supply_source,
    )

    source = cross_supply_source()
    return {
        item.rule_id
        for item in candidates(source, connector_coverage=cross_supply_coverage(source))
    }
