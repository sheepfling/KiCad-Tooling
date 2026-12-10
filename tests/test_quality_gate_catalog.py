"""Consumer gate catalog joins, filters, and source-bound declarations."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.quality_gate_catalog import (
    QualityGateCatalogError,
    _profile_assignments,
    _validated_inputs,
    filter_quality_gates,
    load_quality_gate_catalog,
)
from kicad_tooling.hwrepo.quality_gate_catalog_models import ConsumerPolicy, QualityGateCatalog
from kicad_tooling.quality_gates import main as quality_gates_main

REPOSITORY_ROOT = Path(__file__).parents[1]


def test_catalog_joins_public_rules_to_configured_profiles_and_sources() -> None:
    catalog = load_quality_gate_catalog(REPOSITORY_ROOT)

    assert catalog.total_gate_count >= catalog.configured_gate_count
    assert catalog.configured_gate_count == 12
    assert catalog.selected_gate_count == catalog.total_gate_count
    assert catalog.morphology_status == "not_exposed_by_public_catalog"
    assert catalog.domain_tags_are_advisory is True
    assert catalog.file_scope.include == (
        "kicad_tooling/**/*.py",
        "scripts/**/*.py",
        "tests/**/*.py",
    )
    assert len(catalog.sources.quality_gates_sha256) == 64
    assert len(catalog.sources.consumer_policy_sha256) == 64
    assert len(catalog.sources.ci_entrypoint_sha256) == 64
    assert len(catalog.sources.alphus_catalog_sha256) == 64

    module_roles = next(gate for gate in catalog.gates if gate.selector == "module-roles")
    assert module_roles.policy_section == "checks.module_roles"
    assert len(module_roles.profile_assignments) == 1
    assert module_roles.profile_assignments[0].profile == "module-role-boundaries"
    assert module_roles.profile_assignments[0].rollout == "mainline"
    assert module_roles.profile_assignments[0].ci_enforcement == "blocking"

    unconfigured = next(gate for gate in catalog.gates if not gate.profile_assignments)
    assert unconfigured.selector


def test_gate_filters_use_published_fields_and_consumer_policy() -> None:
    catalog = load_quality_gate_catalog(REPOSITORY_ROOT)

    blocking = filter_quality_gates(catalog, ci_enforcement="blocking")
    assert {gate.selector for gate in blocking} == {"module-roles", "shared-utilities"}

    informational = filter_quality_gates(catalog, ci_enforcement="informational")
    assert {
        assignment.profile for gate in informational for assignment in gate.profile_assignments
    } == {
        "ci-workflows",
        "source-test-coverage",
    }

    provisional = filter_quality_gates(catalog, rollout="provisional")
    assert {
        assignment.profile for gate in provisional for assignment in gate.profile_assignments
    } == {
        "input-contracts",
        "complexity-candidates",
        "test-quality",
        "module-size-candidates",
        "source-test-coverage",
    }

    python_gates = filter_quality_gates(catalog, applies_to="python")
    assert python_gates
    assert all("python" in gate.applies_to for gate in python_gates)

    selected = filter_quality_gates(
        catalog,
        selector="module-roles",
        profile="module-role-boundaries",
        policy_section="checks.module_roles",
    )
    assert [gate.selector for gate in selected] == ["module-roles"]

    built_in = filter_quality_gates(catalog, plugin="built-in")
    assert len(built_in) == catalog.total_gate_count


def test_quality_gate_cli_emits_typed_json_for_the_selected_profile(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "kicad-tooling-quality-gates",
            "--root",
            str(REPOSITORY_ROOT),
            "--format",
            "json",
            "--profile",
            "source-test-coverage",
        ],
    )

    assert quality_gates_main() == 0

    catalog = QualityGateCatalog.model_validate_json(capsys.readouterr().out)
    assert catalog.selected_gate_count == 1
    assert [gate.selector for gate in catalog.gates] == ["source-test-coverage"]


def test_consumer_policy_must_cover_each_configured_profile() -> None:
    inputs, _ = _validated_inputs(REPOSITORY_ROOT / "quality-gates.toml")
    policy = ConsumerPolicy(schema_version=1, profiles=())

    with pytest.raises(QualityGateCatalogError, match="consumer profile policy drift"):
        _profile_assignments(inputs, policy)
