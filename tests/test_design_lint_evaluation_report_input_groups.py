"""Architecture contract for typed stage-to-report input groups."""

from __future__ import annotations

import ast
import inspect
from dataclasses import fields
from types import MappingProxyType, SimpleNamespace
from typing import Literal, cast, get_type_hints

import pytest

from kicad_tooling.hwrepo.connector_coverage_models import ConnectorCoverageReport
from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.control_input_models import ControlInputBiasHeuristicCoverage
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_connectivity_snapshot_models import (
    DesignLintConnectivitySnapshotContext,
)
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_report_inputs import (
    evaluation_report_input,
    report_source_identity,
)
from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationCandidates,
    DesignLintEvaluationPreparation,
    DesignLintEvaluationReportInput,
    DesignLintEvaluationRequest,
    DesignLintFindingDisposition,
    DesignLintResolvedCoverage,
)
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_evidence_validation import (
    ProjectPolicySourceIdentity,
    ReportSourceIdentityEvidence,
)
from kicad_tooling.hwrepo.design_lint_rule_mode_index import DesignLintRuleModeIndex
from kicad_tooling.hwrepo.electrical_contract_peer_context_binding import (
    ElectricalContractPeerContextBinding,
)
from kicad_tooling.hwrepo.i2c_pullup_models import I2cPullupHeuristicCoverage
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract

pytestmark = [pytest.mark.design_lint, pytest.mark.architecture]


def test_report_input_carries_stage_results_as_typed_groups() -> None:
    annotations = get_type_hints(DesignLintEvaluationReportInput)
    field_names = {item.name for item in fields(DesignLintEvaluationReportInput)}

    assert annotations["coverage"] is DesignLintResolvedCoverage
    assert annotations["candidate_results"] is DesignLintEvaluationCandidates
    assert annotations["disposition"] is DesignLintFindingDisposition
    assert annotations["source_identity"] is ReportSourceIdentityEvidence
    assert annotations["native_summary"] == str | None
    assert annotations["native_status"] == Literal["PASS", "FAIL"] | None
    assert annotations["peer_context_binding"] is ElectricalContractPeerContextBinding
    assert get_type_hints(DesignLintEvaluationPreparation)["rule_modes"] is (
        DesignLintRuleModeIndex
    )
    assert annotations["rule_modes"] is DesignLintRuleModeIndex
    assert "catalog" not in field_names
    assert "rule_overrides" not in field_names
    assert "geometry_coverage" not in field_names
    assert "i2c_address_coverage" not in field_names
    assert "pcb_component_inventory_coverage" not in field_names
    assert "stm32_pin_map_coverage" not in field_names
    assert "connector_peer_pin_coverage" not in field_names
    assert "component_peer_pin_coverage" not in field_names
    assert "mapped_check_runs" not in field_names
    assert "policy" not in field_names
    assert "peer_context_binding_issues" not in field_names
    assert "project_id" not in field_names
    assert "coach" not in field_names
    assert "source_hashes" not in field_names
    assert "connector_coverage" not in field_names
    assert "seen" not in field_names
    assert "findings" not in field_names

    resolved_coverage = get_type_hints(DesignLintResolvedCoverage)
    assert resolved_coverage["connector_coverage"] == ConnectorCoverageReport | None
    assert resolved_coverage["control_input_bias"] is ControlInputBiasHeuristicCoverage
    assert resolved_coverage["i2c_pullup_heuristic"] is I2cPullupHeuristicCoverage


def test_report_input_builder_passes_stage_groups_intact() -> None:
    function = ast.parse(inspect.getsource(evaluation_report_input)).body[0]
    calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]
    constructor = next(
        node
        for node in calls
        if isinstance(node.func, ast.Name) and node.func.id == "DesignLintEvaluationReportInput"
    )
    keywords = {item.arg: item.value for item in constructor.keywords}

    for name, expected in (
        ("coverage", "coverage"),
        ("candidate_results", "candidates"),
        ("disposition", "disposition"),
    ):
        value = keywords[name]
        assert isinstance(value, ast.Name)
        assert value.id == expected

    identity = keywords["source_identity"]
    assert isinstance(identity, ast.Call)
    assert isinstance(identity.func, ast.Name)
    assert identity.func.id == "report_source_identity"
    assert len(identity.args) == 1
    assert isinstance(identity.args[0], ast.Name)
    assert identity.args[0].id == "prepared"

    binding = keywords["peer_context_binding"]
    assert isinstance(binding, ast.Attribute)
    assert binding.attr == "peer_context_binding"
    assert isinstance(binding.value, ast.Name)
    assert binding.value.id == "prepared"

    rule_modes = keywords["rule_modes"]
    assert isinstance(rule_modes, ast.Attribute)
    assert rule_modes.attr == "rule_modes"
    assert isinstance(rule_modes.value, ast.Name)
    assert rule_modes.value.id == "prepared"


def test_report_input_builder_rejects_blocked_disposition() -> None:
    disposition = DesignLintFindingDisposition(
        seen=frozenset(),
        findings=(),
        issue="duplicate candidate fingerprint",
    )

    with pytest.raises(ValueError, match="Blocked finding disposition"):
        evaluation_report_input(
            cast(DesignLintEvaluationPreparation, None),
            cast(DesignLintEvaluationCandidates, None),
            disposition,
        )


def test_report_source_identity_snapshots_selected_identity_and_prepared_inventory() -> None:
    source_hashes = {"project.kicad_sch": "source-digest"}
    project_policy_identity = ProjectPolicySourceIdentity(
        project_id="selected-project",
        project_manifest_sha256="a" * 64,
        policy_path="projects/selected/tests/contract.json",
        policy_sha256="b" * 64,
    )
    prepared = cast(
        DesignLintEvaluationPreparation,
        SimpleNamespace(
            request=SimpleNamespace(
                project_id="selected-project",
                coach=SimpleNamespace(netlist_sha256="netlist-digest", observed=None),
                project_policy_identity=project_policy_identity,
                connectivity_snapshot_context=None,
                native_netlist_report_evidence=None,
            ),
            source_hashes=source_hashes,
        ),
    )

    identity = report_source_identity(prepared)

    assert identity.project_id == "selected-project"
    assert identity.source_hashes == source_hashes
    assert identity.source_hashes is not source_hashes
    assert isinstance(identity.source_hashes, MappingProxyType)
    assert identity.netlist_sha256 == "netlist-digest"
    assert identity.connectivity_snapshot is None
    assert identity.project_policy_identity is project_policy_identity
    assert identity.project_manifest_sha256 == "a" * 64
    assert identity.policy_path == "projects/selected/tests/contract.json"
    assert identity.policy_sha256 == "b" * 64

    source_hashes["project.kicad_sch"] = "changed-digest"
    assert identity.source_hashes["project.kicad_sch"] == "source-digest"
    with pytest.raises(TypeError):
        cast(dict[str, str], identity.source_hashes)["project.kicad_sch"] = "changed-digest"


def test_report_source_identity_captures_typed_connectivity_snapshot_context() -> None:
    source_hashes = {"project.kicad_sch": "a" * 64}
    observed = NetlistContract(components={}, nets={})
    context = DesignLintConnectivitySnapshotContext(
        kicad_version="10.0.5",
        toolchain_image="registry.invalid/kicad@sha256:" + "b" * 64,
    )
    prepared = cast(
        DesignLintEvaluationPreparation,
        SimpleNamespace(
            request=SimpleNamespace(
                project_id="selected-project",
                coach=SimpleNamespace(netlist_sha256="c" * 64, observed=observed),
                project_policy_identity=None,
                connectivity_snapshot_context=context,
                native_netlist_report_evidence=None,
            ),
            source_hashes=source_hashes,
        ),
    )

    identity = report_source_identity(prepared)

    assert identity.connectivity_snapshot is not None
    assert identity.connectivity_snapshot.project_id == "selected-project"
    assert identity.connectivity_snapshot.source_hashes == source_hashes
    assert identity.connectivity_snapshot.netlist_sha256 == "c" * 64
    assert identity.connectivity_snapshot.kicad_version == "10.0.5"
    assert identity.connectivity_snapshot.toolchain_image == context.toolchain_image


def test_early_blocked_report_constructs_snapshot_from_typed_request_context() -> None:
    observed = NetlistContract(components={}, nets={})
    context = DesignLintConnectivitySnapshotContext(
        kicad_version="10.0.5",
        toolchain_image="registry.invalid/kicad@sha256:" + "d" * 64,
    )
    request = DesignLintEvaluationRequest(
        project_id="selected-project",
        coach=ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="selected-project",
            source_hashes={"project.kicad_sch": "a" * 64},
            observed=observed,
            netlist_sha256="b" * 64,
        ),
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        control_input_bias_coverage=ControlInputBiasHeuristicCoverage(
            status="PENDING",
            netlist_sha256="c" * 64,
        ),
        connectivity_snapshot_context=context,
    )

    result = prepare_evaluation(request)

    assert result.report is not None
    assert result.report.status == "BLOCKED"
    assert result.report.connectivity_snapshot is not None
    assert result.report.connectivity_snapshot.source_hashes == request.coach.source_hashes
    assert result.report.connectivity_snapshot.netlist_sha256 == request.coach.netlist_sha256
