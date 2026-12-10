"""Mapped-topology run records require authored maps for emitted findings."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_mapped_topology_coverage import (
    mapped_topology_coverage_runs,
)
from kicad_tooling.hwrepo.design_lint_mapped_topology_results import (
    MappedTopologyFindingCounts,
)
from kicad_tooling.hwrepo.design_lint_policy_indexes import DesignLintPolicyIndexes
from kicad_tooling.hwrepo.design_lint_rule_mode_index import DesignLintRuleModeIndex
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.usb_data_path_models import usb_data_path_map_sha256
from tests.usb_data_path_support import usb_data_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.interface_lint,
    pytest.mark.power_lint,
    pytest.mark.rule_gate_integrity,
]


def _rule_modes(policy: DesignLintPolicy) -> DesignLintRuleModeIndex:
    return DesignLintRuleModeIndex(rule_catalog(), DesignLintPolicyIndexes(policy))


def test_unconfigured_mapped_rule_cannot_report_findings() -> None:
    with pytest.raises(ValueError, match="require a project-authored map"):
        mapped_topology_coverage_runs(
            DesignLintPolicy(),
            _rule_modes(DesignLintPolicy()),
            MappedTopologyFindingCounts(usb_data_path_mismatch=1),
            "a" * 64,
        )


def test_unconfigured_mapped_rules_retain_zero_finding_counts() -> None:
    policy = DesignLintPolicy()
    runs = mapped_topology_coverage_runs(
        policy,
        _rule_modes(policy),
        MappedTopologyFindingCounts(),
        "a" * 64,
    )

    assert {run.status for run in runs} == {"NOT_CONFIGURED"}
    assert all(run.finding_count == 0 for run in runs)


def test_usb_map_coverage_uses_canonical_map_digest() -> None:
    usb_map = usb_data_map()
    policy = DesignLintPolicy(usb_data_path_map=usb_map)
    runs = mapped_topology_coverage_runs(
        policy,
        _rule_modes(policy),
        MappedTopologyFindingCounts(),
        "a" * 64,
    )

    usb_run = next(run for run in runs if run.rule_id == "bus.usb_data_path_mismatch")

    assert usb_run.map_sha256 == usb_data_path_map_sha256(usb_map)


def test_prepared_override_index_controls_mapped_check_mode() -> None:
    override = DesignLintRuleOverride(
        rule_id="power.mapped_series_path_mismatch",
        mode="off",
        reason="Disabled for this mapping route regression.",
    )
    policy = DesignLintPolicy(rules=(override,))

    runs = mapped_topology_coverage_runs(
        policy,
        _rule_modes(policy),
        MappedTopologyFindingCounts(),
        "a" * 64,
    )

    path_run = next(run for run in runs if run.rule_id == override.rule_id)
    assert path_run.mode == "off"
