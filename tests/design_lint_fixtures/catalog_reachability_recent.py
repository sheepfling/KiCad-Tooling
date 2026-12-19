"""Reachability cases for voltage and source-geometry screens."""

from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

from kicad_tooling.hwrepo.connector_cross_voltage_inputs import cross_connector_voltage_inputs
from kicad_tooling.hwrepo.connector_mapped_function_voltage import (
    mapped_function_voltage_mismatches,
)
from kicad_tooling.hwrepo.connector_mapped_return_function_voltage import (
    mapped_return_function_voltage_mismatches,
)
from kicad_tooling.hwrepo.connector_mapped_return_voltage import mapped_return_voltage_mismatches
from kicad_tooling.hwrepo.connector_mapped_voltage_labels import mapped_voltage_label_mismatches
from kicad_tooling.hwrepo.connector_native_power_return import native_power_return_sharing
from kicad_tooling.hwrepo.power_pin_voltage_labels import supply_voltage_label_mismatches
from kicad_tooling.hwrepo.power_shared_voltage_labels import shared_supply_voltage_labels
from kicad_tooling.hwrepo.schematic_degenerate_segments import degenerate_segments
from kicad_tooling.hwrepo.schematic_duplicate_junctions import duplicate_junctions
from kicad_tooling.hwrepo.schematic_orphan_labels import orphan_labels
from kicad_tooling.hwrepo.schematic_orphan_no_connects import orphan_no_connects
from kicad_tooling.hwrepo.schematic_source_tree import verified_schematic_sources
from tests.design_lint_fixtures.power_pin_net_roles import supply_pin_on_rail_netlist
from tests.test_connector_mapped_function_voltage import voltage_case as supply_function_case
from tests.test_connector_mapped_return_function_voltage import voltage_case as return_function_case
from tests.test_connector_mapped_return_voltage import voltage_case as return_voltage_case
from tests.test_connector_mapped_voltage_labels import voltage_case as supply_voltage_case
from tests.test_cross_connector_voltage_inputs import voltage_fixture
from tests.test_native_connector_power_return import power_return_fixture
from tests.test_power_shared_voltage_labels import shared_voltage_source
from tests.test_schematic_degenerate_segments import degenerate_segment_fixture
from tests.test_schematic_duplicate_junctions import duplicate_junction_fixture
from tests.test_schematic_orphan_labels import orphan_label_fixture
from tests.test_schematic_orphan_no_connects import orphan_no_connect_fixture


def recent_rule_ids() -> set[str]:
    """Run the corresponding predicates on synthetic sources."""
    reached: set[str] = set()
    if cross_connector_voltage_inputs(voltage_fixture()):
        reached.add("connector.cross_interface_equal_voltage_inputs")
    if native_power_return_sharing(power_return_fixture()):
        reached.add("connector.native_supply_return_share_net")
    for rule, predicate, case in (
        (
            "connector.mapped_supply_function_voltage_mismatch",
            mapped_function_voltage_mismatches,
            supply_function_case("USB_5V", "3V3"),
        ),
        (
            "connector.mapped_return_function_voltage_mismatch",
            mapped_return_function_voltage_mismatches,
            return_function_case("USB_5V", "GND"),
        ),
        (
            "connector.mapped_return_negative_voltage",
            mapped_return_voltage_mismatches,
            return_voltage_case("-5V", "GND"),
        ),
        (
            "connector.mapped_supply_voltage_label_mismatch",
            mapped_voltage_label_mismatches,
            supply_voltage_case("+5V", "3V3"),
        ),
    ):
        if predicate(*case):
            reached.add(rule)
    if supply_voltage_label_mismatches(supply_pin_on_rail_netlist("+5V", function="3V3")):
        reached.add("power.named_supply_voltage_label_mismatch")
    if shared_supply_voltage_labels(shared_voltage_source()):
        reached.add("power.shared_net_distinct_voltage_labels")
    geometry_cases: tuple[
        tuple[str, Callable[[Path], dict[str, str]], Callable[..., object]], ...
    ] = (
        (
            "schematic.degenerate_segment",
            degenerate_fault_fixture,
            degenerate_segments,
        ),
        ("schematic.duplicate_junction", duplicate_junction_fixture, duplicate_junctions),
        ("schematic.orphan_label", orphan_label_fixture, orphan_labels),
        ("schematic.orphan_no_connect", orphan_no_connect_fixture, orphan_no_connects),
    )
    for rule, builder, geometry_predicate in geometry_cases:
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            hashes = builder(root)
            if geometry_predicate(verified_schematic_sources(root, "root.kicad_sch", ".", hashes)):
                reached.add(rule)
    return reached


def degenerate_fault_fixture(root: Path) -> dict[str, str]:
    return degenerate_segment_fixture(root, end="50.8 101.6")
