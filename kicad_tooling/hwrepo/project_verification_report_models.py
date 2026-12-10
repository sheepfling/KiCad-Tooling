"""Typed result model for one selected-project verification run."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .command_evidence_models import CommandEvidence
from .design_lint_report_models import DesignLintReport
from .diagnostics_models import DiagnosticReport
from .doctor_models import TemplateDoctorReport
from .electrical_report_models import ElectricalAnalysisReport
from .model_primitives import Identifier, NonEmptyText, StrictModel
from .native_project_check_models import CheckAllSummary
from .project_static_pipeline_models import ProjectStaticPipelineReport
from .source_state_models import CheckoutInputCaptureComparisonStatus


class ProjectVerificationReport(StrictModel):
    """One local project attempt with retained portable and optional native evidence."""

    schema_version: Literal["1", "2"] = "1"
    lane: Literal["PROJECT_VERIFY"] = "PROJECT_VERIFY"
    build_authorized: Literal[False] = False
    project_id: Identifier
    depth: Literal["portable", "native", "electrical"]
    runner: Literal["none", "local", "container"] = "none"
    run_directory: NonEmptyText
    portable: ProjectStaticPipelineReport | None = None
    doctor: TemplateDoctorReport | None = None
    dependency_command: CommandEvidence | None = None
    native_command: CommandEvidence | None = None
    native: CheckAllSummary | None = None
    design_lint: DesignLintReport | None = None
    electrical: ElectricalAnalysisReport | None = None
    diagnosis: DiagnosticReport | None = None
    status: Literal["PASS", "FAIL", "ERROR"]
    next_actions: tuple[NonEmptyText, ...] = ()
    error: str | None = None

    @model_validator(mode="after")
    def stage_reports_match_selected_project(self) -> ProjectVerificationReport:
        """Keep every selected-project stage report under the root project identity."""
        if self.portable is not None and self.portable.projects != (self.project_id,):
            raise ValueError("Verification portable report must identify only the selected project")
        if self.native is not None and tuple(row.id for row in self.native.projects) != (
            self.project_id,
        ):
            raise ValueError("Verification native report must identify only the selected project")
        for name, report in (
            ("design-lint", self.design_lint),
            ("electrical", self.electrical),
            ("diagnosis", self.diagnosis),
        ):
            if report is not None and report.project_id != self.project_id:
                raise ValueError(
                    f"Verification {name} report project differs from selected project"
                )
        return self

    @model_validator(mode="after")
    def passing_status_matches_stage_reports(self) -> ProjectVerificationReport:
        """A passing aggregate cannot contain a failed, blocked, or incomplete stage."""
        if self.status != "PASS":
            return self
        stage_statuses = (
            ("portable", self.portable.status if self.portable is not None else None),
            ("doctor", self.doctor.status if self.doctor is not None else None),
            ("native", self.native.status if self.native is not None else None),
            ("design-lint", self.design_lint.status if self.design_lint is not None else None),
            ("electrical", self.electrical.status if self.electrical is not None else None),
            ("diagnosis", self.diagnosis.status if self.diagnosis is not None else None),
        )
        unfinished = tuple(name for name, status in stage_statuses if status not in {None, "PASS"})
        if unfinished:
            raise ValueError(
                "Verification status PASS cannot include non-PASS stage reports: "
                + ", ".join(unfinished)
            )
        return self

    @model_validator(mode="after")
    def schema_two_status_matches_selected_depth_evidence(self) -> ProjectVerificationReport:
        if self.schema_version != "2":
            return self
        native_stages = (
            self.doctor,
            self.dependency_command,
            self.native_command,
            self.native,
            self.design_lint,
            self.electrical,
        )
        if self.depth == "portable":
            if self.runner != "none" or any(stage is not None for stage in native_stages):
                raise ValueError("Portable verification cannot contain native-depth evidence")
        elif self.electrical is not None and self.depth != "electrical":
            raise ValueError("Native-depth verification cannot contain electrical evidence")

        if self.doctor is not None and (
            not self.doctor.native_requested
            or self.doctor.electrical_requested != (self.depth == "electrical")
        ):
            raise ValueError("Verification doctor request differs from the selected depth")

        if self.status == "ERROR" and (self.error is None or not self.error.strip()):
            raise ValueError("Schema-v2 verification errors require a non-empty error detail")
        if self.status == "ERROR":
            return self
        if self.status == "PASS" and self.error is not None:
            raise ValueError("Schema-v2 verification cannot pass with an error detail")
        if self.status == "FAIL" and self.error is not None:
            raise ValueError("Schema-v2 verification FAIL cannot carry error detail")
        evidence_gap = self._schema_two_pass_evidence_gap()
        if self.status == "PASS" and evidence_gap is not None:
            raise ValueError(evidence_gap)
        if self.status == "FAIL" and evidence_gap is None:
            raise ValueError(
                "Schema-v2 verification FAIL requires incomplete or failing selected-depth evidence"
            )
        return self

    def _schema_two_pass_evidence_gap(self) -> str | None:
        stage_statuses = (
            ("portable", self.portable.status if self.portable is not None else None),
            ("doctor", self.doctor.status if self.doctor is not None else None),
            ("native", self.native.status if self.native is not None else None),
            ("design-lint", self.design_lint.status if self.design_lint is not None else None),
            ("electrical", self.electrical.status if self.electrical is not None else None),
            ("diagnosis", self.diagnosis.status if self.diagnosis is not None else None),
        )
        unfinished = tuple(name for name, status in stage_statuses if status not in {None, "PASS"})
        if unfinished:
            return "Verification status PASS cannot include non-PASS stage reports: " + ", ".join(
                unfinished
            )
        portable = self.portable
        if portable is None or portable.status != "PASS":
            return "Schema-v2 verification PASS requires a passing portable report"
        source_capture = portable.source_capture
        if (
            source_capture is None
            or source_capture.status != CheckoutInputCaptureComparisonStatus.STABLE
        ):
            return "Schema-v2 verification PASS requires stable checkout evidence"

        if self.depth in {"native", "electrical"}:
            if self.runner not in {"local", "container"}:
                return "Native verification PASS requires a selected runner"
            if self.doctor is None or self.doctor.status != "PASS":
                return "Native verification PASS requires passing doctor evidence"
            native = self.native
            if native is None or native.status != "PASS" or not native.projects:
                return "Native verification PASS requires a passing native summary"
            if any(project.status != "PASS" for project in native.projects):
                return "Native verification PASS requires passing selected projects"
            if self.runner == "local":
                if self.dependency_command is not None or self.native_command is not None:
                    return "Local verification cannot carry container command evidence"
            elif not _successful_command(self.dependency_command) or not _successful_command(
                self.native_command
            ):
                return "Container verification PASS requires successful command evidence"

        if self.depth == "electrical" and (
            self.electrical is None or self.electrical.status != "PASS"
        ):
            return "Electrical verification PASS requires passing electrical evidence"
        return None


def _successful_command(command: CommandEvidence | None) -> bool:
    return command is not None and command.returncode == 0 and command.error is None
