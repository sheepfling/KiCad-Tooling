"""Keep active I3C, Ethernet, and USB source-replay owners and fixtures mapped."""

from __future__ import annotations

import tomllib
from collections import defaultdict

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from tests.design_lint_fixture_reachability import (
    fixture_module_path,
    implementation_source_path,
    rule_fixture_references,
)
from tests.lint_architecture_support import REPO_ROOT

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.architecture,
]

_PROTOCOL_RULE_PREFIXES = ("bus.i3c_", "bus.ethernet_")
_ADDITIONAL_RULE_IDS = frozenset(
    {
        "bus.usb_data_polarity_label_mismatch",
        "bus.usb_dp_dm_same_net",
        "bus.usb_signal_on_named_rail",
        "bus.usb_unconnected_data_pin",
    }
)
_REPORT_ROUTE = "tests/test_design_lint_report_protocol_candidate_sources.py"


def test_active_protocol_and_usb_netlist_owners_and_fixtures_are_mapped() -> None:
    catalog = rule_catalog(theme="interfaces", status="active")
    expected_tests: dict[str, set[str]] = defaultdict(set)
    unresolved: list[str] = []
    selected_rules = tuple(
        rule
        for rule in catalog.rules
        if rule.rule_id.startswith(_PROTOCOL_RULE_PREFIXES) or rule.rule_id in _ADDITIONAL_RULE_IDS
    )
    for rule in selected_rules:
        owner = implementation_source_path(rule.implementation_owner)
        expected_tests[owner].add(_REPORT_ROUTE)
        for reference in rule_fixture_references(rule):
            module = fixture_module_path(reference)
            if module is None:
                unresolved.append(reference)
            else:
                expected_tests[owner].add(module.relative_to(REPO_ROOT).as_posix())

    policy = tomllib.loads((REPO_ROOT / "quality-gates.toml").read_text(encoding="utf-8"))
    relationships = policy["checks"]["source_test_coverage"]["relationships"]
    mapped = {item["source"]: set(item["tests"]) for item in relationships}
    assert len(mapped) == len(relationships), "source/test map sources must be unique"

    missing: dict[str, list[str]] = {}
    for owner, tests in expected_tests.items():
        missing_tests = tests - mapped.get(owner, set())
        if missing_tests:
            missing[owner] = sorted(missing_tests)

    assert not unresolved, f"Active protocol/USB fixtures must resolve: {unresolved}"
    assert {rule.rule_id for rule in selected_rules} == {
        "bus.i3c_generic_connector_pair_review",
        "bus.i3c_sda_scl_same_net",
        "bus.i3c_signal_on_named_rail",
        "bus.i3c_unconnected_pin",
        "bus.ethernet_data_label_mismatch",
        "bus.ethernet_generic_connector_pair_review",
        "bus.ethernet_management_label_mismatch",
        "bus.ethernet_management_unconnected_pin",
        "bus.ethernet_data_unconnected_pin",
        "bus.ethernet_management_signal_on_named_rail",
        "bus.ethernet_signal_on_named_rail",
        "bus.usb_data_polarity_label_mismatch",
        "bus.usb_dp_dm_same_net",
        "bus.usb_signal_on_named_rail",
        "bus.usb_unconnected_data_pin",
    }
    assert len(expected_tests) == 14, "The current route has fourteen predicate-owner modules"
    assert not missing, (
        "Every active protocol and USB netlist owner must map its catalogued fault, control, and "
        f"metamorphic suites and saved-report route: {missing}"
    )
