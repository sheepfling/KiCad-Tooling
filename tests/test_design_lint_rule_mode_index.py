"""Guard catalog-plus-policy mode resolution at design-lint boundaries."""

from __future__ import annotations

from dataclasses import FrozenInstanceError, fields
from inspect import signature
from types import MappingProxyType
from typing import get_type_hints

import pytest

from kicad_tooling.hwrepo.can_peer_reference_coverage import can_peer_reference_coverage
from kicad_tooling.hwrepo.component_peer_pin_coverage import component_peer_pin_rule_coverage
from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationPreparation
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_mapped_topology_coverage import mapped_topology_coverage_runs
from kicad_tooling.hwrepo.design_lint_peer_evaluation import scan_peer_design_lint_evidence
from kicad_tooling.hwrepo.design_lint_policy_indexes import DesignLintPolicyIndexes
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_rule_mode_index import DesignLintRuleModeIndex
from kicad_tooling.hwrepo.design_lint_schematic_coverage import resolve_schematic_geometry_coverage
from kicad_tooling.hwrepo.digital_peer_voltage_coverage import digital_peer_voltage_coverage
from kicad_tooling.hwrepo.i2c_peer_reference_coverage import i2c_peer_reference_coverage
from kicad_tooling.hwrepo.rs485_peer_reference_coverage import rs485_peer_reference_coverage
from kicad_tooling.hwrepo.serial_peer_reference_coverage import serial_peer_reference_coverage
from kicad_tooling.hwrepo.spi_peer_reference_coverage import spi_peer_reference_coverage
from kicad_tooling.hwrepo.usb_peer_reference_coverage import usb_peer_reference_coverage
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]

RULE_ID = "component.peer_power_output_unconnected"


def test_rule_mode_index_resolves_and_retains_its_sources() -> None:
    catalog = rule_catalog()
    override = DesignLintRuleOverride(
        rule_id=RULE_ID,
        mode="off",
        reason="Keep this candidate disabled in the focused mode-index regression.",
    )
    policy = DesignLintPolicy(rules=(override,))
    policy_indexes = DesignLintPolicyIndexes(policy)
    modes = DesignLintRuleModeIndex(catalog, policy_indexes)
    default_rule = next(item for item in catalog.rules if item.rule_id != RULE_ID)

    assert modes.catalog is catalog
    assert modes.policy is policy
    assert modes.overrides[override.rule_id] is override
    assert modes.mode_for(override.rule_id) == "off"
    assert modes.mode_for(default_rule.rule_id) == default_rule.default_mode
    assert modes.has_override(override.rule_id)
    assert modes.has_any_override((override.rule_id,))
    assert not modes.has_override(default_rule.rule_id)
    assert isinstance(modes._default_modes, MappingProxyType)
    with pytest.raises(TypeError):
        modes.overrides[override.rule_id] = override  # type: ignore[index]
    with pytest.raises(FrozenInstanceError):
        modes.catalog = catalog  # type: ignore[misc]


def test_rule_mode_index_rejects_overrides_absent_from_active_catalog() -> None:
    override = DesignLintRuleOverride(
        rule_id="connector.repeated_pin_function",
        mode="off",
        reason="This rule is absent from the power-only catalog.",
    )
    policy_indexes = DesignLintPolicyIndexes(DesignLintPolicy(rules=(override,)))

    with pytest.raises(ValueError, match="absent from the active catalog"):
        DesignLintRuleModeIndex(rule_catalog(theme="power"), policy_indexes)


def test_peer_and_mapped_coverage_boundaries_receive_one_mode_index() -> None:
    services = (
        can_peer_reference_coverage,
        component_peer_pin_rule_coverage,
        digital_peer_voltage_coverage,
        i2c_peer_reference_coverage,
        mapped_topology_coverage_runs,
        rs485_peer_reference_coverage,
        resolve_schematic_geometry_coverage,
        scan_peer_design_lint_evidence,
        serial_peer_reference_coverage,
        spi_peer_reference_coverage,
        usb_peer_reference_coverage,
    )
    for service in services:
        parameters = signature(service).parameters
        assert "rule_modes" in parameters
        assert "default_modes" not in parameters
        assert "overrides" not in parameters
        assert get_type_hints(service)["rule_modes"] is DesignLintRuleModeIndex

    assert get_type_hints(DesignLintEvaluationPreparation)["rule_modes"] is (
        DesignLintRuleModeIndex
    )


def test_rule_mode_index_has_one_small_catalog_policy_owner() -> None:
    source = HWREPO / "design_lint_rule_mode_index.py"
    assert line_count(source) < IMPLEMENTATION_MAX_LINES
    assert tuple(item.name for item in fields(DesignLintRuleModeIndex)) == (
        "catalog",
        "policy_indexes",
        "_default_modes",
    )
    assert source.is_file()
