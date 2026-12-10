"""Bind direct design-lint evaluation to the selected project identity."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.connector_return_distribution_models import (
    ConnectorReturnDistributionMap,
    ConnectorReturnDistributionRequirement,
)
from kicad_tooling.hwrepo.control_input_models import ControlInputBiasHeuristicCoverage
from kicad_tooling.hwrepo.crystal_network_models import CrystalNetworkMap
from kicad_tooling.hwrepo.design_lint_component_map_identity import component_map_sha256
from kicad_tooling.hwrepo.design_lint_evaluation_candidates import scan_evaluation_candidates
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_report_inputs import blocked_disposition_report
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_finding_models import (
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_evidence_validation import (
    ProjectPolicySourceIdentity,
)
from kicad_tooling.hwrepo.i2c_address_models import I2cAddressMap
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupHeuristicCoverage
from kicad_tooling.hwrepo.native_netlist_evidence_models import NativeNetlistEvidenceIdentity
from kicad_tooling.hwrepo.project_models import ProjectKind
from kicad_tooling.hwrepo.rc_filter_models import RcFilterMap
from kicad_tooling.hwrepo.regulator_feedback_models import RegulatorFeedbackMap
from kicad_tooling.hwrepo.signal_divider_models import SignalDividerMap
from tests.design_lint_evaluation_identity_support import _attempt_map_write, _request

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


@pytest.mark.parametrize(
    ("source_hashes", "native_summary"),
    [
        ({"kicad/main.kicad_sch": "b" * 64}, None),
        ({}, "build/native-summary.json"),
    ],
    ids=["source-hashes", "native-summary"],
)
def test_cross_project_coach_evidence_is_blocked_before_candidate_preparation(
    source_hashes: Mapping[str, str],
    native_summary: str | None,
) -> None:
    result = prepare_evaluation(
        _request(
            project_id="selected-project",
            coach_project_id="other-project",
            source_hashes=source_hashes,
            native_summary=native_summary,
            native_netlist_evidence_identity=(
                NativeNetlistEvidenceIdentity(
                    summary_sha256="c" * 64,
                    netlist_sha256="a" * 64,
                    command_sha256="d" * 64,
                )
                if native_summary is not None
                else None
            ),
        )
    )

    assert result.prepared is None
    assert result.report is not None
    assert result.report.status == "BLOCKED"
    assert result.report.project_id == "selected-project"
    assert result.report.netlist_sha256 is None
    assert result.report.source_hashes == {}
    expected_issue = (
        "Contract coach evidence belongs to project 'other-project', "
        "not requested project 'selected-project'"
    )
    assert result.report.issues == (expected_issue,)
    assert result.report.status_basis is not None
    cause = result.report.status_basis.causes[0]
    assert cause.code == "coach_project_identity_mismatch"
    assert cause.coach_project_identity_mismatch is not None
    assert cause.coach_project_identity_mismatch.requested_project_id == "selected-project"
    assert cause.coach_project_identity_mismatch.observed_project_id == "other-project"
    mismatch = cause.coach_project_identity_mismatch
    assert mismatch.observed_project_kind is ProjectKind.SCHEMATIC
    assert dict(mismatch.observed_source_hashes or {}) == dict(source_hashes)
    assert mismatch.observed_netlist_sha256 == "a" * 64
    assert mismatch.observed_native_summary == native_summary
    assert mismatch.observed_native_status == ("PASS" if native_summary is not None else None)
    assert mismatch.observed_native_netlist_evidence_identity == (
        NativeNetlistEvidenceIdentity(
            summary_sha256="c" * 64,
            netlist_sha256="a" * 64,
            command_sha256="d" * 64,
        )
        if native_summary is not None
        else None
    )
    if mismatch.observed_source_hashes:
        with pytest.raises(TypeError):
            _attempt_map_write(mismatch.observed_source_hashes, "mutated.kicad_sch", "e" * 64)

    restored = type(result.report).model_validate_json(result.report.model_dump_json())
    restored_mismatch = restored.status_basis.causes[0].coach_project_identity_mismatch
    assert restored_mismatch == mismatch


def test_evaluation_projects_request_policy_identity_onto_early_blocked_report() -> None:
    override = DesignLintRuleOverride(
        rule_id="connector.repeated_pin_function",
        mode="block",
        reason="Keep this project-owned override in the blocked report.",
    )
    identity = ProjectPolicySourceIdentity(
        project_id="selected-project",
        project_manifest_sha256="c" * 64,
        policy_path="projects/selected/tests/contract.json",
        policy_sha256="d" * 64,
    )
    request = _request(
        project_id="selected-project",
        coach_project_id="other-project",
        policy=DesignLintPolicy(rules=(override,)),
    )
    request = replace(request, project_policy_identity=identity)

    preparation = prepare_evaluation(request)
    report = evaluate_request(request)

    assert preparation.report is not None
    assert preparation.report.project_manifest_sha256 == identity.project_manifest_sha256
    assert preparation.report.policy_path == identity.policy_path
    assert preparation.report.policy_sha256 == identity.policy_sha256
    assert preparation.report.rule_overrides == (override,)
    assert report.status == "BLOCKED"
    assert report.project_manifest_sha256 == identity.project_manifest_sha256
    assert report.policy_path == identity.policy_path
    assert report.policy_sha256 == identity.policy_sha256
    assert report.rule_overrides == (override,)


def test_missing_evidence_report_retains_policy_and_configured_map_identity() -> None:
    override = DesignLintRuleOverride(
        rule_id="connector.repeated_pin_function",
        mode="block",
        reason="Keep this project-owned override in the missing-evidence report.",
    )
    identity = ProjectPolicySourceIdentity(
        project_id="selected-project",
        project_manifest_sha256="e" * 64,
        policy_path="projects/selected/tests/contract.json",
        policy_sha256="f" * 64,
    )
    distribution_map = ConnectorReturnDistributionMap(
        requirements=(
            ConnectorReturnDistributionRequirement(
                id="usb-return-budget",
                interface_id="usb-port",
                minimum_signal_pin_count=1,
                maximum_signal_to_return_ratio=2.0,
                basis="Synthetic reviewed USB return-contact budget",
            ),
        )
    )
    address_map = I2cAddressMap.model_construct(basis="test", segments=())
    crystal_map = CrystalNetworkMap.model_construct(basis="test", networks=())
    feedback_map = RegulatorFeedbackMap.model_construct(basis="test", regulators=())
    divider_map = SignalDividerMap.model_construct(basis="test", dividers=())
    rc_filter_map = RcFilterMap.model_construct(filters=())
    request = _request(
        project_id="selected-project",
        coach_project_id="selected-project",
        policy=DesignLintPolicy(
            rules=(override,),
            i2c_address_map=address_map,
            crystal_network_map=crystal_map,
            regulator_feedback_map=feedback_map,
            signal_divider_map=divider_map,
            rc_filter_map=rc_filter_map,
            connector_return_distribution_map=distribution_map,
        ),
    )
    unavailable_coach = request.coach.model_copy(
        update={
            "status": "BLOCKED",
            "observed": None,
            "netlist_sha256": None,
            "issues": ("Synthetic native netlist evidence is unavailable",),
        }
    )
    request = replace(request, coach=unavailable_coach, project_policy_identity=identity)

    preparation = prepare_evaluation(request)
    report = evaluate_request(request)

    assert preparation.report is not None
    assert preparation.report.project_manifest_sha256 == identity.project_manifest_sha256
    assert preparation.report.policy_path == identity.policy_path
    assert preparation.report.policy_sha256 == identity.policy_sha256
    assert preparation.report.rule_overrides == (override,)
    assert preparation.report.connector_return_distribution.map_sha256 == component_map_sha256(
        distribution_map
    )
    assert preparation.report.rc_filter_coverage.map_sha256 == component_map_sha256(rc_filter_map)
    assert report.status == "BLOCKED"
    assert report.project_manifest_sha256 == identity.project_manifest_sha256
    assert report.policy_path == identity.policy_path
    assert report.policy_sha256 == identity.policy_sha256
    assert report.rule_overrides == (override,)
    for coverage, authored_map in (
        (report.i2c_address_coverage, address_map),
        (report.crystal_network_coverage, crystal_map),
        (report.regulator_feedback_coverage, feedback_map),
        (report.signal_divider_coverage, divider_map),
        (report.rc_filter_coverage, rc_filter_map),
        (report.connector_return_distribution, distribution_map),
    ):
        assert coverage.status == "BLOCKED"
        assert coverage.map_sha256 == component_map_sha256(authored_map)


def test_blocked_control_coverage_report_keeps_policy_identity_at_construction() -> None:
    identity = ProjectPolicySourceIdentity(
        project_id="selected-project",
        project_manifest_sha256="1" * 64,
        policy_path="projects/selected/tests/contract.json",
        policy_sha256="2" * 64,
    )
    request = replace(
        _request(project_id="selected-project", coach_project_id="selected-project"),
        project_policy_identity=identity,
        control_input_bias_coverage=ControlInputBiasHeuristicCoverage(
            status="PENDING",
            netlist_sha256="b" * 64,
        ),
    )

    preparation = prepare_evaluation(request)

    assert preparation.report is not None
    assert preparation.report.status == "BLOCKED"
    assert preparation.report.project_manifest_sha256 == identity.project_manifest_sha256
    assert preparation.report.policy_path == identity.policy_path
    assert preparation.report.policy_sha256 == identity.policy_sha256


def test_blocked_i2c_coverage_report_keeps_policy_identity_at_construction() -> None:
    identity = ProjectPolicySourceIdentity(
        project_id="selected-project",
        project_manifest_sha256="3" * 64,
        policy_path="projects/selected/tests/contract.json",
        policy_sha256="4" * 64,
    )
    request = replace(
        _request(project_id="selected-project", coach_project_id="selected-project"),
        project_policy_identity=identity,
        i2c_pullup_heuristic_coverage=I2cPullupHeuristicCoverage(
            status="PENDING",
            netlist_sha256="b" * 64,
        ),
    )

    preparation = prepare_evaluation(request)

    assert preparation.report is not None
    assert preparation.report.status == "BLOCKED"
    assert preparation.report.project_manifest_sha256 == identity.project_manifest_sha256
    assert preparation.report.policy_path == identity.policy_path
    assert preparation.report.policy_sha256 == identity.policy_sha256


def test_matching_coach_evidence_reaches_prepared_candidate_route() -> None:
    result = prepare_evaluation(
        _request(project_id="selected-project", coach_project_id="selected-project")
    )

    assert result.report is None
    assert result.prepared is not None


def test_absent_heuristic_coverage_is_normalized_before_theme_and_report_routes() -> None:
    request = _request(project_id="selected-project", coach_project_id="selected-project")

    result = prepare_evaluation(request)

    assert result.prepared is not None
    prepared = result.prepared
    control_coverage = prepared.coverage.control_input_bias
    i2c_coverage = prepared.coverage.i2c_pullup_heuristic
    assert isinstance(control_coverage, ControlInputBiasHeuristicCoverage)
    assert isinstance(i2c_coverage, I2cPullupHeuristicCoverage)
    assert control_coverage.status == "NOT_CONFIGURED"
    assert i2c_coverage.status == "NOT_CONFIGURED"
    assert prepared.candidate_inputs.control.input_bias_coverage is control_coverage
    assert prepared.candidate_inputs.bus.i2c_pullup.coverage is i2c_coverage

    report = evaluate_request(request)

    assert report.control_input_bias_coverage == control_coverage
    assert report.i2c_pullup_heuristic_coverage == i2c_coverage


def test_pending_heuristic_coverage_survives_normal_and_blocked_report_routes() -> None:
    control_coverage = ControlInputBiasHeuristicCoverage(status="PENDING")
    i2c_coverage = I2cPullupHeuristicCoverage(status="PENDING")
    override = DesignLintRuleOverride(
        rule_id="connector.repeated_pin_function",
        mode="block",
        reason="Keep the exact override through blocked disposition assembly.",
    )
    identity = ProjectPolicySourceIdentity(
        project_id="selected-project",
        project_manifest_sha256="5" * 64,
        policy_path="projects/selected/tests/contract.json",
        policy_sha256="6" * 64,
    )
    request = replace(
        _request(
            project_id="selected-project",
            coach_project_id="selected-project",
            policy=DesignLintPolicy(rules=(override,)),
        ),
        control_input_bias_coverage=control_coverage,
        i2c_pullup_heuristic_coverage=i2c_coverage,
        project_policy_identity=identity,
    )

    result = prepare_evaluation(request)

    assert result.prepared is not None
    prepared = result.prepared
    assert prepared.coverage.control_input_bias is control_coverage
    assert prepared.coverage.i2c_pullup_heuristic is i2c_coverage
    assert prepared.candidate_inputs.control.input_bias_coverage is control_coverage
    assert prepared.candidate_inputs.bus.i2c_pullup.coverage is i2c_coverage

    normal_report = evaluate_request(request)
    blocked_report = blocked_disposition_report(
        prepared,
        scan_evaluation_candidates(prepared),
        "duplicate finding fingerprint",
    )

    assert normal_report.control_input_bias_coverage == control_coverage
    assert normal_report.i2c_pullup_heuristic_coverage == i2c_coverage
    assert normal_report.rule_overrides == (override,)
    assert blocked_report.control_input_bias_coverage == control_coverage
    assert blocked_report.i2c_pullup_heuristic_coverage == i2c_coverage
    assert blocked_report.project_manifest_sha256 == identity.project_manifest_sha256
    assert blocked_report.policy_path == identity.policy_path
    assert blocked_report.policy_sha256 == identity.policy_sha256
    assert blocked_report.rule_overrides == (override,)
