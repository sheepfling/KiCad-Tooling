"""Keep evaluation policy snapshots immutable and consistent across adapters."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from types import MappingProxyType

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate, evaluate_request
from kicad_tooling.hwrepo.design_lint_finding_models import (
    DesignLintIgnore,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.design_lint_policy_indexes import (
    DesignLintPolicyIndexes,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_rule_mode_index import DesignLintRuleModeIndex
from tests.design_lint_evaluation_identity_support import _attempt_map_write, _request

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_netlist_digest_without_project_source_provenance_remains_unbound() -> None:
    result = prepare_evaluation(
        _request(
            project_id="selected-project",
            coach_project_id="synthetic-project",
            source_hashes={},
            native_summary=None,
            netlist_sha256="a" * 64,
        )
    )

    assert result.report is None
    assert result.prepared is not None
    assert result.prepared.candidate_inputs.observed is result.prepared.request.coach.observed
    assert result.prepared.candidate_inputs.catalog is result.prepared.rule_modes.catalog
    assert (
        result.prepared.candidate_inputs.bus.netlist_sha256
        == result.prepared.request.coach.netlist_sha256
    )


def test_prepared_source_hashes_and_policy_indexes_are_immutable() -> None:
    initial_result = prepare_evaluation(
        _request(project_id="selected-project", coach_project_id="selected-project")
    )
    assert initial_result.prepared is not None
    initial = initial_result.prepared
    assert initial.request.rule_modes is None
    assert initial.rule_modes.policy_indexes.policy is initial.request.policy
    override = DesignLintRuleOverride(
        rule_id="component.peer_power_output_unconnected",
        mode="off",
        reason="Preserve the override while snapshotting evaluation policy.",
    )
    ignored = DesignLintIgnore(
        rule_id="component.peer_power_output_unconnected",
        fingerprint="c" * 64,
        reason="Preserve the ignore while snapshotting evaluation policy.",
    )
    policy = DesignLintPolicy(rules=(override,), ignores=(ignored,))
    policy_indexes = DesignLintPolicyIndexes(policy)
    rule_modes = DesignLintRuleModeIndex(initial.rule_modes.catalog, policy_indexes)
    result = prepare_evaluation(
        _request(
            project_id="selected-project",
            coach_project_id="selected-project",
            policy=policy,
            rule_modes=rule_modes,
        )
    )
    assert result.prepared is not None
    prepared = result.prepared
    assert prepared.request.rule_modes is rule_modes
    assert prepared.rule_modes.policy_indexes is policy_indexes
    source_hashes = dict(prepared.source_hashes)
    snapshot = replace(prepared, source_hashes=source_hashes)

    source_hashes.clear()

    assert snapshot.source_hashes
    assert snapshot.rule_modes.overrides[override.rule_id] is override
    assert snapshot.rule_modes.mode_for(override.rule_id) == "off"
    assert snapshot.rule_modes.policy_indexes.ignore_index[ignored.fingerprint] is ignored
    assert all(
        isinstance(value, MappingProxyType)
        for value in (
            snapshot.source_hashes,
            snapshot.rule_modes.overrides,
            snapshot.rule_modes.policy_indexes.ignore_index,
        )
    )
    with pytest.raises(TypeError):
        _attempt_map_write(snapshot.rule_modes.overrides, override.rule_id, override)
    with pytest.raises(TypeError):
        _attempt_map_write(
            snapshot.rule_modes.policy_indexes.ignore_index,
            ignored.fingerprint,
            ignored,
        )
    with pytest.raises(TypeError):
        _attempt_map_write(snapshot.source_hashes, "kicad/other.kicad_sch", "d" * 64)


def test_policy_indexes_are_immutable_and_reused_by_preparation() -> None:
    override = DesignLintRuleOverride(
        rule_id="component.peer_power_output_unconnected",
        mode="off",
        reason="Use one project policy snapshot across capture and evaluation.",
    )
    ignored = DesignLintIgnore(
        rule_id=override.rule_id,
        fingerprint="d" * 64,
        reason="Keep the finding decision in the same policy snapshot.",
    )
    policy = DesignLintPolicy(rules=(override,), ignores=(ignored,))
    indexes = DesignLintPolicyIndexes(policy)
    rule_modes = DesignLintRuleModeIndex(rule_catalog(), indexes)

    assert indexes.rule_overrides[override.rule_id] is override
    assert indexes.ignore_index[ignored.fingerprint] is ignored
    assert isinstance(indexes.rule_overrides, MappingProxyType)
    assert isinstance(indexes.ignore_index, MappingProxyType)
    with pytest.raises(TypeError):
        _attempt_map_write(indexes.rule_overrides, override.rule_id, None)
    with pytest.raises(TypeError):
        _attempt_map_write(indexes.ignore_index, ignored.fingerprint, None)

    result = prepare_evaluation(
        _request(
            project_id="selected-project",
            coach_project_id="selected-project",
            policy=policy,
            rule_modes=rule_modes,
        )
    )
    assert result.prepared is not None
    assert result.prepared.request.rule_modes is rule_modes
    assert result.prepared.rule_modes.policy_indexes is indexes
    assert result.prepared.rule_modes.policy_indexes.ignore_index is indexes.ignore_index
    assert result.prepared.rule_modes.overrides[override.rule_id] is override
    assert result.prepared.rule_modes.policy_indexes.ignore_index[ignored.fingerprint] is ignored

    equal_but_distinct_indexes = DesignLintPolicyIndexes(policy)
    equal_but_distinct_modes = DesignLintRuleModeIndex(
        result.prepared.rule_modes.catalog,
        equal_but_distinct_indexes,
    )
    with pytest.raises(ValueError, match="request's rule-mode index"):
        replace(result.prepared, rule_modes=equal_but_distinct_modes)


def test_report_keeps_rule_overrides_in_project_policy_order() -> None:
    overrides = (
        DesignLintRuleOverride(
            rule_id="component.peer_power_output_unconnected",
            mode="off",
            reason="Keep the first project decision first in the report.",
        ),
        DesignLintRuleOverride(
            rule_id="component.unconnected_supply_pin",
            mode="block",
            reason="Keep the second project decision second in the report.",
        ),
    )
    policy = DesignLintPolicy(rules=overrides)

    report = evaluate_request(
        _request(
            project_id="selected-project",
            coach_project_id="selected-project",
            policy=policy,
        )
    )

    assert report.rule_overrides == overrides


def test_policy_indexes_cannot_be_routed_with_a_different_policy() -> None:
    indexes = DesignLintPolicyIndexes(DesignLintPolicy())
    rule_modes = DesignLintRuleModeIndex(rule_catalog(), indexes)
    other_policy = DesignLintPolicy(
        rules=(
            DesignLintRuleOverride(
                rule_id="component.peer_power_output_unconnected",
                mode="off",
                reason="This is a distinct policy snapshot.",
            ),
        )
    )

    with pytest.raises(ValueError, match="different policy snapshot"):
        prepare_evaluation(
            _request(
                project_id="selected-project",
                coach_project_id="selected-project",
                policy=other_policy,
                rule_modes=rule_modes,
            )
        )


def test_unbound_synthetic_coach_still_reaches_lower_level_preparation() -> None:
    result = prepare_evaluation(
        _request(
            project_id="selected-project",
            coach_project_id="synthetic-project",
            source_hashes={},
            netlist_sha256=None,
        )
    )

    assert result.report is None
    assert result.prepared is not None


@pytest.mark.parametrize(
    ("project_id", "coach_project_id", "source_hashes"),
    [
        ("selected-project", "selected-project", {"kicad/main.kicad_sch": "b" * 64}),
        ("selected-project", "other-project", {"kicad/main.kicad_sch": "b" * 64}),
        ("selected-project", "synthetic-project", {}),
    ],
    ids=["source-bound", "cross-project-blocked", "unbound-synthetic"],
)
def test_typed_evaluator_and_legacy_adapter_return_the_same_report(
    project_id: str,
    coach_project_id: str,
    source_hashes: Mapping[str, str],
) -> None:
    request = _request(
        project_id=project_id,
        coach_project_id=coach_project_id,
        source_hashes=source_hashes,
    )

    typed_report = evaluate_request(request)
    adapter_report = evaluate(project_id, request.coach, request.policy)

    assert typed_report.model_dump(mode="json") == adapter_report.model_dump(mode="json")
