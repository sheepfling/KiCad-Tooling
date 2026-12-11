"""Keep named-rail protocol heuristics in focused interface modules."""

from __future__ import annotations

import ast

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from kicad_tooling.package_assets import REQUIRED_WHEEL_ASSETS
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]

TYPED_SIGNAL_RULES = frozenset(
    {
        "bus.i2c_signal_on_named_rail",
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

    for rule_id in TYPED_LINE_RULES:
        assert TYPED_LINE_OWNER in catalog[rule_id].implementation_refs


def test_usb_cc_named_rail_uses_a_packaged_source_bound_candidate_owner() -> None:
    predicate_path = HWREPO / "usb_c_cc_named_rail.py"
    predicate = ast.parse(predicate_path.read_text(encoding="utf-8"))
    direct_evidence_maps = [
        node
        for node in ast.walk(predicate)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Candidate"
        and any(
            keyword.arg == "evidence" and isinstance(keyword.value, ast.Dict)
            for keyword in node.keywords
        )
    ]
    imports_evidence_owner = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "design_lint_usb_c_cc_named_rail_candidate_evidence"
        and {alias.name for alias in node.names}
        >= {
            "UsbCcNamedRailCandidate",
            "build_usb_cc_named_rail_source_evidence",
        }
        for node in ast.walk(predicate)
    )
    rule = next(
        item for item in rule_catalog().rules if item.rule_id == "bus.usb_c_cc_signal_on_named_rail"
    )
    evidence_module = "kicad_tooling/hwrepo/design_lint_usb_c_cc_named_rail_candidate_evidence.py"
    expected_references = {
        f"{evidence_module}#UsbCcNamedRailSourceEvidence",
        f"{evidence_module}#UsbCcNamedRailCandidate",
        f"{evidence_module}#build_usb_cc_named_rail_source_evidence",
        f"{evidence_module}#project_usb_cc_named_rail_evidence",
    }

    assert not direct_evidence_maps
    assert imports_evidence_owner
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/usb_c_cc_named_rail.py#usb_c_cc_signal_on_named_rail_candidates"
    )
    assert expected_references <= set(rule.implementation_refs)
    assert (
        "tests.test_usb_c_cc_named_rail."
        "test_candidate_retains_named_rail_source_and_rejects_projection_mismatch"
    ) in rule.metamorphic_fixtures
    assert evidence_module in REQUIRED_WHEEL_ASSETS
