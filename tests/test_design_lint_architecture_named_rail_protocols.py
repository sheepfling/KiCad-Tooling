"""Keep named-rail protocol heuristics in focused interface modules."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]

TYPED_SIGNAL_RULES = frozenset(
    {
        "bus.i2c_signal_on_named_rail",
        "bus.i2s_signal_on_named_rail",
        "bus.jtag_signal_on_named_rail",
        "bus.swd_signal_on_named_rail",
        "bus.i3c_signal_on_named_rail",
        "bus.spi_signal_on_named_rail",
        "bus.serial_signal_on_named_rail",
        "bus.can_signal_on_named_rail",
        "bus.ethernet_signal_on_named_rail",
        "bus.ethernet_management_signal_on_named_rail",
        "bus.usb_signal_on_named_rail",
        "bus.rs485_signal_on_named_rail",
        "bus.usb_c_sbu_signal_on_named_rail",
    }
)
TYPED_SIGNAL_OWNER = (
    "kicad_tooling/hwrepo/design_lint_named_rail_candidate_evidence.py#NamedRailSignalCandidate"
)
CONNECTOR_PIN_EVIDENCE = (
    "kicad_tooling/hwrepo/named_rail_pin_evidence.py#assigned_named_rail_connector_pins"
)
CONNECTOR_CANDIDATE_REFERENCES = (
    "kicad_tooling/hwrepo/connector_identity.py#connector_candidate_references"
)
CAN_MODULE_DATA_ROLE = "kicad_tooling/hwrepo/can_signal_functions.py#can_module_data_role"
CAN_MODULE_IDENTITY = "kicad_tooling/hwrepo/can_signal_functions.py#explicit_can_module_identity"
CAN_CONTEXTUAL_COM_SIGNAL = (
    "kicad_tooling/hwrepo/can_signal_functions.py#has_contextual_can_com_signal"
)
I2C_TWO_WIRE_CANDIDATES = (
    "kicad_tooling/hwrepo/design_lint_two_wire_signal_candidates.py#two_wire_signal_candidates"
)
I2C_PROJECT_INSPECTION = (
    "kicad_tooling/hwrepo/design_lint_project_inspection.py#inspect_design_lint_request"
)
I2C_GLOBAL_POWER_SYMBOL_LANE = (
    "kicad_tooling/ci_hosted_i2c_com_power_symbol.py#i2c_com_global_power_symbol_fixture_lane"
)
I3C_TWO_WIRE_CANDIDATES = (
    "kicad_tooling/hwrepo/design_lint_two_wire_signal_candidates.py#two_wire_signal_candidates"
)
I3C_PROJECT_INSPECTION = (
    "kicad_tooling/hwrepo/design_lint_project_inspection.py#inspect_design_lint_request"
)
I3C_GLOBAL_POWER_SYMBOL_LANE = (
    "kicad_tooling/ci_hosted_i3c_com_power_symbol.py#i3c_com_global_power_symbol_fixture_lane"
)
JTAG_GLOBAL_POWER_SYMBOL_LANE = (
    "kicad_tooling/ci_hosted_jtag_com_power_symbol.py#jtag_com_global_power_symbol_fixture_lane"
)
SWD_GLOBAL_POWER_SYMBOL_LANE = (
    "kicad_tooling/ci_hosted_swd_com_power_symbol.py#swd_com_global_power_symbol_fixture_lane"
)
POWER_SYMBOL_CONTEXT = (
    "kicad_tooling/ci_hosted_power_symbol_context.py#source_bound_power_symbol_context"
)
POWER_SYMBOL_EVALUATION_REQUEST = (
    "kicad_tooling/ci_hosted_power_symbol_context.py#source_bound_power_symbol_evaluation_request"
)
SPI_SIGNAL_CANDIDATES = (
    "kicad_tooling/hwrepo/design_lint_spi_signal_candidates.py#spi_signal_candidates"
)
SPI_BUS_CANDIDATES = (
    "kicad_tooling/hwrepo/design_lint_spi_bus_candidates.py#spi_protocol_bus_candidates"
)
SPI_PROJECT_INSPECTION = (
    "kicad_tooling/hwrepo/design_lint_project_inspection.py#inspect_design_lint_request"
)
SPI_GLOBAL_POWER_SYMBOL_LANE = (
    "kicad_tooling/ci_hosted_spi_com_power_symbol.py#spi_com_global_power_symbol_fixture_lane"
)
TYPED_LINE_RULES = frozenset({"bus.can_line_on_named_rail", "bus.rs485_line_on_named_rail"})
TYPED_LINE_OWNER = (
    "kicad_tooling/hwrepo/design_lint_named_rail_line_candidate_evidence.py#NamedRailLineCandidate"
)


def test_named_rail_protocol_rules_use_focused_predicate_owners() -> None:
    owner_functions = {
        "bus.i2c_signal_on_named_rail": (
            "i2c_signal_named_rail.py",
            "kicad_tooling/hwrepo/i2c_signal_named_rail.py#i2c_signal_on_named_rail_candidates",
        ),
        "bus.i2s_signal_on_named_rail": (
            "i2s_signal_named_rail.py",
            "kicad_tooling/hwrepo/i2s_signal_named_rail.py#i2s_signal_on_named_rail_candidates",
        ),
        "bus.jtag_signal_on_named_rail": (
            "jtag_signal_inventory.py",
            "kicad_tooling/hwrepo/jtag_signal_inventory.py#jtag_named_rail_signal_pins",
        ),
        "bus.swd_signal_on_named_rail": (
            "swd_signal_named_rail.py",
            "kicad_tooling/hwrepo/swd_signal_named_rail.py#swd_signal_on_named_rail_candidates",
        ),
        "bus.serial_signal_on_named_rail": (
            "serial_signal_named_rail.py",
            "kicad_tooling/hwrepo/serial_signal_named_rail.py#serial_signal_on_named_rail_candidates",
        ),
        "bus.spi_signal_on_named_rail": (
            "spi_signal_named_rail.py",
            "kicad_tooling/hwrepo/spi_signal_named_rail.py#spi_signal_on_named_rail_candidates",
        ),
        "bus.can_signal_on_named_rail": (
            "can_signal_named_rail.py",
            "kicad_tooling/hwrepo/can_signal_named_rail.py#can_signal_on_named_rail_candidates",
        ),
        "bus.can_line_on_named_rail": (
            "can_line_named_rail.py",
            "kicad_tooling/hwrepo/can_line_named_rail.py#can_line_on_named_rail_candidates",
        ),
        "bus.ethernet_signal_on_named_rail": (
            "bus_ethernet_signal_named_rail.py",
            "kicad_tooling/hwrepo/bus_ethernet_signal_named_rail.py#ethernet_signal_on_named_rail_candidates",
        ),
        "bus.ethernet_management_signal_on_named_rail": (
            "bus_ethernet_management_named_rail.py",
            "kicad_tooling/hwrepo/bus_ethernet_management_named_rail.py#ethernet_management_signal_on_named_rail_candidates",
        ),
        "bus.usb_signal_on_named_rail": (
            "bus_usb_signal_named_rail.py",
            "kicad_tooling/hwrepo/bus_usb_signal_named_rail.py#usb_signal_on_named_rail_candidates",
        ),
        "bus.usb_c_cc_signal_on_named_rail": (
            "usb_c_cc_named_rail.py",
            "kicad_tooling/hwrepo/usb_c_cc_named_rail.py#usb_c_cc_signal_on_named_rail_candidates",
        ),
        "bus.usb_c_sbu_signal_on_named_rail": (
            "usb_c_sbu_named_rail.py",
            "kicad_tooling/hwrepo/usb_c_sbu_named_rail.py#usb_c_sbu_signal_on_named_rail_candidates",
        ),
        "bus.i3c_signal_on_named_rail": (
            "i3c_signal_named_rail.py",
            "kicad_tooling/hwrepo/i3c_signal_named_rail.py#i3c_signal_on_named_rail_candidates",
        ),
        "bus.rs485_signal_on_named_rail": (
            "rs485_signal_named_rail.py",
            "kicad_tooling/hwrepo/rs485_signal_named_rail.py#rs485_signal_on_named_rail_candidates",
        ),
        "bus.rs485_line_on_named_rail": (
            "rs485_line_named_rail.py",
            "kicad_tooling/hwrepo/rs485_line_named_rail.py#rs485_line_on_named_rail_candidates",
        ),
    }
    catalog = {item.rule_id: item for item in rule_catalog().rules}
    for shared_name in ("named_rail_roles.py", "named_rail_pin_evidence.py"):
        assert line_count(HWREPO / shared_name) < IMPLEMENTATION_MAX_LINES
    assert line_count(HWREPO / "design_lint_named_rail_candidate_evidence.py") < (
        IMPLEMENTATION_MAX_LINES
    )
    assert line_count(HWREPO / "can_signal_functions.py") < IMPLEMENTATION_MAX_LINES
    assert line_count(HWREPO / "i2s_endpoint_inventory.py") < IMPLEMENTATION_MAX_LINES
    assert line_count(HWREPO / "jtag_signal_inventory.py") < IMPLEMENTATION_MAX_LINES
    assert line_count(HWREPO / "swd_endpoint_inventory.py") < IMPLEMENTATION_MAX_LINES
    assert line_count(HWREPO / "swd_signal_named_rail.py") < IMPLEMENTATION_MAX_LINES
    assert line_count(HWREPO / "design_lint_named_rail_line_candidate_evidence.py") < (
        IMPLEMENTATION_MAX_LINES
    )

    for rule_id, (filename, owner_reference) in owner_functions.items():
        rule = catalog[rule_id]
        assert line_count(HWREPO / filename) < IMPLEMENTATION_MAX_LINES
        assert rule.theme == "interfaces"
        assert rule.implementation_owner == owner_reference
        assert owner_reference in rule.implementation_refs

    for rule_id in TYPED_SIGNAL_RULES:
        assert TYPED_SIGNAL_OWNER in catalog[rule_id].implementation_refs

    i2s_refs = catalog["bus.i2s_signal_on_named_rail"].implementation_refs
    assert (
        "kicad_tooling/hwrepo/i2s_endpoint_inventory.py#I2sEndpointInventory.named_rail_signal_pins"
        in i2s_refs
    )
    assert CONNECTOR_PIN_EVIDENCE in i2s_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in i2s_refs

    jtag_refs = catalog["bus.jtag_signal_on_named_rail"].implementation_refs
    assert (
        "kicad_tooling/hwrepo/jtag_signal_inventory.py#JtagEndpointInventory.named_rail_signal_pins"
        in jtag_refs
    )
    assert "kicad_tooling/hwrepo/jtag_signal_inventory.py#jtag_signal_roles" in jtag_refs
    assert CONNECTOR_PIN_EVIDENCE in jtag_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in jtag_refs

    swd_refs = catalog["bus.swd_signal_on_named_rail"].implementation_refs
    assert (
        "kicad_tooling/hwrepo/swd_endpoint_inventory.py#SwdEndpointInventory.named_rail_signal_pins"
        in swd_refs
    )
    assert "kicad_tooling/hwrepo/swd_endpoint_inventory.py#swd_function_role" in swd_refs
    assert CONNECTOR_PIN_EVIDENCE in swd_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in swd_refs
    assert (
        "kicad_tooling/hwrepo/swd_signal_named_rail.py#swd_signal_on_named_rail_candidates"
        in swd_refs
    )
    assert (
        "kicad_tooling/hwrepo/design_lint_bus_named_rail_candidates.py#bus_named_rail_candidates"
        in swd_refs
    )
    assert (
        "kicad_tooling/hwrepo/design_lint_project_inspection.py#inspect_design_lint_request"
        in swd_refs
    )
    assert SWD_GLOBAL_POWER_SYMBOL_LANE in swd_refs
    assert POWER_SYMBOL_CONTEXT in swd_refs
    assert POWER_SYMBOL_EVALUATION_REQUEST in swd_refs

    assert CONNECTOR_PIN_EVIDENCE in catalog["bus.i2c_signal_on_named_rail"].implementation_refs
    assert I2C_TWO_WIRE_CANDIDATES in catalog["bus.i2c_signal_on_named_rail"].implementation_refs
    assert I2C_PROJECT_INSPECTION in catalog["bus.i2c_signal_on_named_rail"].implementation_refs
    assert (
        I2C_GLOBAL_POWER_SYMBOL_LANE in catalog["bus.i2c_signal_on_named_rail"].implementation_refs
    )
    assert (
        POWER_SYMBOL_EVALUATION_REQUEST
        in catalog["bus.i2c_signal_on_named_rail"].implementation_refs
    )
    assert (
        CONNECTOR_CANDIDATE_REFERENCES
        in catalog["bus.i2c_signal_on_named_rail"].implementation_refs
    )
    assert CONNECTOR_PIN_EVIDENCE in catalog["bus.spi_signal_on_named_rail"].implementation_refs
    assert SPI_SIGNAL_CANDIDATES in catalog["bus.spi_signal_on_named_rail"].implementation_refs
    assert SPI_BUS_CANDIDATES in catalog["bus.spi_signal_on_named_rail"].implementation_refs
    assert SPI_PROJECT_INSPECTION in catalog["bus.spi_signal_on_named_rail"].implementation_refs
    assert (
        SPI_GLOBAL_POWER_SYMBOL_LANE in catalog["bus.spi_signal_on_named_rail"].implementation_refs
    )
    assert (
        POWER_SYMBOL_EVALUATION_REQUEST
        in catalog["bus.spi_signal_on_named_rail"].implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/jtag_signal_named_rail.py#jtag_signal_on_named_rail_candidates"
        in catalog["bus.jtag_signal_on_named_rail"].implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/design_lint_bus_named_rail_candidates.py#bus_named_rail_candidates"
        in catalog["bus.jtag_signal_on_named_rail"].implementation_refs
    )
    assert (
        "kicad_tooling/hwrepo/design_lint_project_inspection.py#inspect_design_lint_request"
        in catalog["bus.jtag_signal_on_named_rail"].implementation_refs
    )
    assert (
        JTAG_GLOBAL_POWER_SYMBOL_LANE
        in catalog["bus.jtag_signal_on_named_rail"].implementation_refs
    )
    assert POWER_SYMBOL_CONTEXT in catalog["bus.jtag_signal_on_named_rail"].implementation_refs
    assert (
        POWER_SYMBOL_EVALUATION_REQUEST
        in catalog["bus.jtag_signal_on_named_rail"].implementation_refs
    )
    assert (
        CONNECTOR_CANDIDATE_REFERENCES
        in catalog["bus.spi_signal_on_named_rail"].implementation_refs
    )
    assert CONNECTOR_PIN_EVIDENCE in catalog["bus.can_signal_on_named_rail"].implementation_refs
    assert (
        CONNECTOR_CANDIDATE_REFERENCES
        in catalog["bus.can_signal_on_named_rail"].implementation_refs
    )
    assert CAN_MODULE_DATA_ROLE in catalog["bus.can_signal_on_named_rail"].implementation_refs
    assert CAN_MODULE_IDENTITY in catalog["bus.can_signal_on_named_rail"].implementation_refs
    assert CAN_CONTEXTUAL_COM_SIGNAL in catalog["bus.can_signal_on_named_rail"].implementation_refs
    assert (
        POWER_SYMBOL_EVALUATION_REQUEST
        in catalog["bus.can_signal_on_named_rail"].implementation_refs
    )
    assert (
        CONNECTOR_PIN_EVIDENCE
        in catalog["bus.ethernet_management_signal_on_named_rail"].implementation_refs
    )
    assert (
        CONNECTOR_CANDIDATE_REFERENCES
        in catalog["bus.ethernet_management_signal_on_named_rail"].implementation_refs
    )
    sbu_refs = catalog["bus.usb_c_sbu_signal_on_named_rail"].implementation_refs
    assert CONNECTOR_PIN_EVIDENCE in sbu_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in sbu_refs
    i3c_refs = catalog["bus.i3c_signal_on_named_rail"].implementation_refs
    assert CONNECTOR_PIN_EVIDENCE in i3c_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in i3c_refs
    assert I3C_TWO_WIRE_CANDIDATES in i3c_refs
    assert I3C_PROJECT_INSPECTION in i3c_refs
    assert I3C_GLOBAL_POWER_SYMBOL_LANE in i3c_refs
    assert POWER_SYMBOL_CONTEXT in i3c_refs
    assert POWER_SYMBOL_EVALUATION_REQUEST in i3c_refs
    rs485_refs = catalog["bus.rs485_signal_on_named_rail"].implementation_refs
    assert CONNECTOR_PIN_EVIDENCE in rs485_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in rs485_refs

    for rule_id in TYPED_LINE_RULES:
        assert TYPED_LINE_OWNER in catalog[rule_id].implementation_refs
    can_line_refs = catalog["bus.can_line_on_named_rail"].implementation_refs
    assert CONNECTOR_PIN_EVIDENCE in can_line_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in can_line_refs
    usb_signal_refs = catalog["bus.usb_signal_on_named_rail"].implementation_refs
    assert CONNECTOR_PIN_EVIDENCE in usb_signal_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in usb_signal_refs
    assert "kicad_tooling/hwrepo/named_rail_roles.py#named_rail_role_clue" in usb_signal_refs
    usb_c_cc_refs = catalog["bus.usb_c_cc_signal_on_named_rail"].implementation_refs
    assert CONNECTOR_PIN_EVIDENCE in usb_c_cc_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in usb_c_cc_refs
    ethernet_signal_refs = catalog["bus.ethernet_signal_on_named_rail"].implementation_refs
    assert CONNECTOR_PIN_EVIDENCE in ethernet_signal_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in ethernet_signal_refs
    rs485_line_refs = catalog["bus.rs485_line_on_named_rail"].implementation_refs
    assert CONNECTOR_PIN_EVIDENCE in rs485_line_refs
    assert CONNECTOR_CANDIDATE_REFERENCES in rs485_line_refs
