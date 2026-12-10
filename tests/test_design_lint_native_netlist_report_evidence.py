"""Native artifact hashes must follow accepted design-lint report identity."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.control_input_models import ControlInputBiasHeuristicCoverage
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_native_evidence import (
    native_netlist_report_evidence_for_project,
)
from kicad_tooling.hwrepo.design_lint_evaluation_types import DesignLintEvaluationRequest
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.design_lint_report_native_evidence_models import (
    NativeNetlistReportEvidence,
)
from kicad_tooling.hwrepo.native_netlist_evidence_models import NativeNetlistEvidenceIdentity
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.pcb_component_inventory_models import (
    PcbComponentInventoryCoverageReport,
    PcbVariantPopulationCoverage,
    PcbVariantPopulationEvidence,
)
from kicad_tooling.hwrepo.project_models import ProjectKind

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.architecture]

REPOSITORY = Path(__file__).resolve().parents[1]
TOOLING = REPOSITORY / "kicad_tooling" / "hwrepo"


def _native_identity() -> NativeNetlistEvidenceIdentity:
    return NativeNetlistEvidenceIdentity(
        summary_sha256="c" * 64,
        netlist_sha256="a" * 64,
        command_sha256="d" * 64,
    )


def _request(
    *,
    control_coverage: ControlInputBiasHeuristicCoverage | None = None,
) -> DesignLintEvaluationRequest:
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="selected-project",
        project_kind=ProjectKind.SCHEMATIC,
        source_hashes={"kicad/main.kicad_sch": "b" * 64},
        observed=NetlistContract(components={}, nets={}),
        netlist_sha256="a" * 64,
        native_summary="build/native-summary.json",
        native_status="PASS",
    )
    return DesignLintEvaluationRequest(
        project_id="selected-project",
        coach=coach,
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        control_input_bias_coverage=control_coverage,
        native_netlist_evidence_identity=_native_identity(),
    )


def test_normal_report_retains_native_artifact_identity_through_round_trip() -> None:
    report = evaluate_request(_request())

    assert report.schema_version == "55"
    assert report.native_netlist_evidence == NativeNetlistReportEvidence(
        project_id="selected-project",
        summary_path="build/native-summary.json",
        summary_status="PASS",
        artifact_identity=_native_identity(),
    )
    restored = DesignLintReport.model_validate_json(report.model_dump_json())
    assert restored.native_netlist_evidence == report.native_netlist_evidence


def test_post_acceptance_blocked_report_retains_native_artifact_identity() -> None:
    report = evaluate_request(
        _request(
            control_coverage=ControlInputBiasHeuristicCoverage(
                status="PENDING",
                netlist_sha256="e" * 64,
            )
        )
    )

    assert report.status == "BLOCKED"
    assert report.schema_version == "55"
    assert report.native_netlist_evidence is not None
    assert report.native_netlist_evidence.artifact_identity == _native_identity()


def _v15_variant_report_input(
    *,
    include_snapshot_identity: bool,
) -> tuple[dict[str, object], PcbVariantPopulationCoverage, dict[str, str]]:
    """Build a current report input with one completed named-variant receipt."""
    source_hashes = {
        "projects/selected/main.kicad_pro": "c" * 64,
        "projects/selected/main.kicad_sch": "b" * 64,
        "projects/selected/main.kicad_pcb": "d" * 64,
    }
    request = _request()
    coach = request.coach.model_copy(update={"source_hashes": source_hashes})
    base = evaluate_request(replace(request, coach=coach))
    variant_coverage = PcbVariantPopulationCoverage(
        status="COMPLETE",
        project_path="projects/selected/main.kicad_pro",
        project_sha256=source_hashes["projects/selected/main.kicad_pro"],
        schematic_path="projects/selected/main.kicad_sch",
        schematic_sha256=source_hashes["projects/selected/main.kicad_sch"],
        board_path="projects/selected/main.kicad_pcb",
        board_sha256=source_hashes["projects/selected/main.kicad_pcb"],
        kicad_version="10.0.5",
        image="registry.example/kicad:10.0.5@sha256:" + "e" * 64,
        board_variant_probe_path="build/variant/probe.py",
        board_variant_probe_sha256="1" * 64,
        board_variant_request_path="build/variant/request.json",
        board_variant_request_sha256="2" * 64,
        board_variant_command_path="build/variant/probe.command.json",
        board_variant_command_sha256="3" * 64,
        board_variant_presence_snapshot_path=(
            "build/variant/board-variants.json" if include_snapshot_identity else None
        ),
        board_variant_presence_snapshot_sha256="4" * 64 if include_snapshot_identity else None,
        evidence=(
            PcbVariantPopulationEvidence(
                variant="Assembly A",
                netlist_path="build/variant/assembly.netlist.xml",
                netlist_sha256="5" * 64,
                netlist_command_path="build/variant/assembly.netlist.command.json",
                netlist_command_sha256="6" * 64,
                board_all_positions_path="build/variant/all.csv",
                board_all_positions_sha256="7" * 64,
                board_all_command_path="build/variant/all.command.json",
                board_all_command_sha256="8" * 64,
                board_fitted_positions_path="build/variant/fitted.csv",
                board_fitted_positions_sha256="9" * 64,
                board_fitted_command_path="build/variant/fitted.command.json",
                board_fitted_command_sha256="a" * 64,
            ),
        ),
    )
    inventory = PcbComponentInventoryCoverageReport(
        board_path="projects/selected/main.kicad_pcb",
        board_sha256=source_hashes["projects/selected/main.kicad_pcb"],
        variant_population=variant_coverage,
    )
    report_input = dict(base.model_dump())
    report_input["schema_version"] = "15"
    report_input["pcb_component_inventory"] = inventory
    return report_input, variant_coverage, source_hashes


def test_v15_round_trip_retains_and_binds_named_variant_presence_snapshot() -> None:
    report_input, variant_coverage, source_hashes = _v15_variant_report_input(
        include_snapshot_identity=True
    )

    report = DesignLintReport.model_validate(report_input)
    restored = DesignLintReport.model_validate_json(report.model_dump_json())

    assert restored.schema_version == "15"
    assert restored.pcb_component_inventory.variant_population == variant_coverage
    assert restored.source_hashes == source_hashes


def test_v15_rejects_complete_named_variant_coverage_without_snapshot_identity() -> None:
    report_input, _, _ = _v15_variant_report_input(include_snapshot_identity=False)

    with pytest.raises(ValidationError, match="needs the variant presence snapshot"):
        DesignLintReport.model_validate(report_input)


def test_rejected_project_native_identity_stays_out_of_requested_report_root() -> None:
    coach = _request().coach.model_copy(update={"project_id": "other-project"})
    observed = native_netlist_report_evidence_for_project(
        requested_project_id="selected-project",
        coach=coach,
        artifact_identity=_native_identity(),
    )

    assert observed is None


def test_unaccepted_coach_does_not_attach_native_artifact_identity() -> None:
    coach = ContractCoachReport(
        status="BLOCKED",
        project_id="selected-project",
        issues=("Native netlist contains no component records",),
    )

    observed = native_netlist_report_evidence_for_project(
        requested_project_id="selected-project",
        coach=coach,
        artifact_identity=_native_identity(),
    )

    assert observed is None


def test_report_rejects_native_identity_without_v14_or_newer_matching_hash() -> None:
    with pytest.raises(ValidationError, match="schema version 14 through 23"):
        DesignLintReport(
            schema_version="13",
            status="BLOCKED",
            project_id="selected-project",
            native_summary="build/native-summary.json",
            native_status="PASS",
            native_netlist_evidence=NativeNetlistReportEvidence(
                project_id="selected-project",
                summary_path="build/native-summary.json",
                summary_status="PASS",
                artifact_identity=_native_identity(),
            ),
        )

    with pytest.raises(ValidationError, match="netlist digest"):
        DesignLintReport(
            schema_version="14",
            status="BLOCKED",
            project_id="selected-project",
            netlist_sha256="f" * 64,
            native_summary="build/native-summary.json",
            native_status="PASS",
            native_netlist_evidence=NativeNetlistReportEvidence(
                project_id="selected-project",
                summary_path="build/native-summary.json",
                summary_status="PASS",
                artifact_identity=_native_identity(),
            ),
        )


def test_native_evidence_owners_stay_within_review_size() -> None:
    for source in (
        TOOLING / "design_lint_evaluation_native_evidence.py",
        TOOLING / "design_lint_report_native_evidence_models.py",
    ):
        assert len(source.read_text(encoding="utf-8").splitlines()) < 500
