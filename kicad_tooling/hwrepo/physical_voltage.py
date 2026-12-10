"""Review one saved measured-voltage channel against project-authored limits."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from .contracts import write_model
from .evidence import digest
from .measured_channel_evidence import (
    OptionalProjectModelRead,
    ProjectModelCapture,
    load_measured_channel,
    read_optional_project_model,
    read_project_model,
)
from .measured_series_models import MeasuredSeriesReport
from .measured_series_receipts import RETAINED_MEASUREMENT_ARTIFACTS
from .measured_source_freshness_models import MeasuredSourceFreshnessRecord
from .physical_voltage_html import render_physical_voltage
from .physical_voltage_models import (
    PhysicalVoltageReviewReport,
    VoltageCapture,
    VoltageRequirement,
    VoltageViolation,
)
from .source_bound_receipt_publication import staged_source_bound_receipt
from .source_state_models import freeze_path_digest_inventory


@dataclass(frozen=True, slots=True)
class VoltageInputs:
    measured_path: Path
    measured_sha256: str
    measured: MeasuredSeriesReport
    capture_source: ProjectModelCapture[VoltageCapture]
    requirement_source: OptionalProjectModelRead[VoltageRequirement]
    source_freshness: MeasuredSourceFreshnessRecord
    artifact_issues: tuple[str, ...]
    times: tuple[Decimal, ...]
    values: tuple[Decimal, ...]
    issues: tuple[str, ...]

    @property
    def source_current(self) -> bool:
        """Keep the existing review policy on the captured typed observation."""
        return self.source_freshness.is_current


@dataclass(frozen=True, slots=True)
class PhysicalVoltageFreshnessEvidence:
    """Captured physical-test inputs that must remain unchanged through publication."""

    root: Path
    project_id: str
    measured_receipt: Path
    capture_file: Path
    requirement_file: Path | None
    inputs: VoltageInputs

    def verify(self) -> None:
        """Reject source/evidence changes while keeping captured stale states reportable."""
        if (
            load_voltage_inputs(
                self.root,
                self.project_id,
                self.measured_receipt,
                self.capture_file,
                self.requirement_file,
            )
            != self.inputs
        ):
            raise ValueError("Physical-test source or selected evidence changed during export")


def load_voltage_inputs(
    root: Path,
    project_id: str,
    measured_receipt: Path,
    capture_file: Path,
    requirement_file: Path | None,
) -> VoltageInputs:
    capture_source = read_project_model(root, project_id, capture_file, VoltageCapture)
    capture = capture_source.model
    if capture.project_id != project_id:
        raise ValueError("Capture context identifies a different project")
    channel = load_measured_channel(
        root,
        project_id,
        measured_receipt,
        capture.source_csv,
        capture.source_sha256,
        capture.channel,
    )
    requirement_source = read_optional_project_model(
        root, project_id, requirement_file, VoltageRequirement
    )
    requirement = requirement_source.model
    issues: list[str] = list(requirement_source.issues)
    if requirement is not None and requirement.project_id != project_id:
        requirement_source = requirement_source.invalidated(
            "Requirement identifies a different project."
        )
        requirement = None
        issues = list(requirement_source.issues)
    issues.extend(channel.issues)
    return VoltageInputs(
        measured_path=channel.measured_path,
        measured_sha256=channel.measured_sha256,
        measured=channel.measured,
        capture_source=capture_source,
        requirement_source=requirement_source,
        source_freshness=channel.source_freshness,
        artifact_issues=channel.artifact_issues,
        times=channel.times,
        values=channel.values,
        issues=tuple(issues),
    )


def evaluate_voltage_inputs(
    root: Path, directory: Path, inputs: VoltageInputs
) -> PhysicalVoltageReviewReport:
    """Apply the existing exact-sample voltage review to loaded source evidence."""
    measured = inputs.measured
    capture = inputs.capture_source.model
    requirement = inputs.requirement_source.model
    issues = list(inputs.issues)
    measured_unit = next(
        (channel.unit for channel in measured.channels if channel.column == capture.channel),
        None,
    )
    source_matches = (
        measured.source == capture.source_csv and measured.source_sha256 == capture.source_sha256
    )
    if not inputs.source_current or not source_matches or inputs.artifact_issues:
        status = "STALE"
    elif measured.status != "PASS" or not inputs.values or capture.kind != "voltage_envelope":
        status = "UNSUPPORTED"
        if capture.kind != "voltage_envelope":
            issues.append(f"Measurement kind {capture.kind!r} has no voltage-envelope review.")
    elif requirement is None or requirement.limit is None:
        status = "NO_LIMIT"
        if requirement is not None:
            issues.append("Requirement has no authored voltage limit.")
    elif (
        requirement.kind != "voltage_envelope"
        or requirement.test_id != capture.test_id
        or requirement.channel != capture.channel
    ):
        status = "NO_LIMIT"
        issues.append("Selected requirement does not cover this test and channel.")
    elif capture.unit != "V" or requirement.unit != "V" or measured_unit != "V":
        status = "UNIT_MISMATCH"
        issues.append(
            "Capture, measured channel, and requirement must all declare V; no unit conversion is inferred."
        )
    elif dict(capture.conditions) != dict(requirement.conditions):
        status = "CONDITION_MISMATCH"
        issues.append("Capture conditions differ from the authored requirement conditions.")
    else:
        status = "PASS"
    violation_count = 0
    first_violation: VoltageViolation | None = None
    limit = requirement.limit if requirement is not None and status in {"PASS", "FAIL"} else None
    if limit is not None:
        for index, (time, value) in enumerate(zip(inputs.times, inputs.values, strict=True)):
            if (limit.minimum_v is not None and value < limit.minimum_v) or (
                limit.maximum_v is not None and value > limit.maximum_v
            ):
                violation_count += 1
                if first_violation is None:
                    first_violation = VoltageViolation(
                        sample_index=index, time_seconds=time, value_v=value
                    )
        if violation_count:
            status = "FAIL"
            issues.append(
                f"{violation_count} retained sample(s) exceed the authored voltage envelope."
            )
    return PhysicalVoltageReviewReport(
        status=status,
        project_id=capture.project_id,
        measured_receipt=inputs.measured_path.relative_to(root).as_posix(),
        measured_receipt_sha256=inputs.measured_sha256,
        capture_path=inputs.capture_source.path.relative_to(root).as_posix(),
        capture_sha256=inputs.capture_source.sha256,
        requirement_path=None
        if inputs.requirement_source.path is None
        else inputs.requirement_source.path.relative_to(root).as_posix(),
        requirement_sha256=inputs.requirement_source.sha256,
        requirement_state=inputs.requirement_source.state,
        capture=capture,
        requirement=requirement,
        source_current=inputs.source_current,
        source_freshness=inputs.source_freshness,
        source_sha256=capture.source_sha256,
        samples=len(inputs.values),
        measured_unit=measured_unit,
        observed_min=min(inputs.values) if inputs.values else None,
        observed_max=max(inputs.values) if inputs.values else None,
        violation_count=violation_count,
        first_violation=first_violation,
        issues=tuple(issues),
        output_directory=str(directory),
    )


def build_physical_voltage_review(
    root: Path,
    project_id: str,
    measured_receipt: Path,
    capture_file: Path,
    requirement_file: Path | None = None,
    output: Path | None = None,
) -> PhysicalVoltageReviewReport:
    """Display saved voltage data and apply only compatible, authored numeric limits."""
    root = root.resolve()
    target = output or Path("build/physical-voltage") / f"{project_id}-{uuid4().hex[:12]}"
    inputs = load_voltage_inputs(root, project_id, measured_receipt, capture_file, requirement_file)
    freshness = PhysicalVoltageFreshnessEvidence(
        root=root,
        project_id=project_id,
        measured_receipt=measured_receipt,
        capture_file=capture_file,
        requirement_file=requirement_file,
        inputs=inputs,
    )
    freshness.verify()
    with staged_source_bound_receipt(freshness, project_id, target) as publication:
        report = evaluate_voltage_inputs(root, publication.output_directory, inputs)
        files: dict[str, str] = {}
        if not inputs.artifact_issues:
            for name in RETAINED_MEASUREMENT_ARTIFACTS:
                shutil.copy2(
                    inputs.measured_path.parent / name,
                    publication.staging_directory / name,
                )
                files[name] = digest(publication.staging_directory / name)
                if files[name] != inputs.measured.artifacts_sha256[name]:
                    raise ValueError(f"Retained measurement artifact changed during copy: {name}")
        capture_copy = publication.staging_directory / "capture.json"
        capture_copy.write_bytes(inputs.capture_source.content)
        files["capture.json"] = digest(capture_copy)
        if files["capture.json"] != inputs.capture_source.sha256:
            raise ValueError("Capture context changed during copy")
        requirement_source = inputs.requirement_source
        if (
            requirement_source.path is not None
            and requirement_source.sha256 is not None
            and requirement_source.content is not None
        ):
            requirement_copy = publication.staging_directory / "requirement.json"
            requirement_copy.write_bytes(requirement_source.content)
            files["requirement.json"] = digest(requirement_copy)
            if files["requirement.json"] != requirement_source.sha256:
                raise ValueError("Selected requirement changed during copy")
        index = publication.staging_directory / "index.html"
        index.write_text(
            render_physical_voltage(
                report, inputs.times, inputs.values, bool(files.get("source.csv"))
            ),
            encoding="utf-8",
        )
        files["index.html"] = digest(index)
        report = report.model_copy(update={"artifacts_sha256": freeze_path_digest_inventory(files)})
        write_model(publication.staging_directory / "physical-voltage.json", report)
    return report
