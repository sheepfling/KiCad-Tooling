"""Review a saved temperature channel against project-authored limits."""

from __future__ import annotations

import hashlib
import shutil
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from .contracts import model_json_bytes, write_model
from .evidence import digest
from .measured_channel_evidence import (
    MeasuredChannelEvidence,
    OptionalProjectModelRead,
    ProjectModelCapture,
    load_measured_channel,
    read_optional_project_model,
    read_project_model,
)
from .measured_envelope_plot import render_measured_envelope_plot
from .measured_series_receipts import RETAINED_MEASUREMENT_ARTIFACTS
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import freeze_path_digest_inventory
from .thermal_review_html import render_thermal_review
from .thermal_review_models import (
    TemperatureCapture,
    TemperatureRequirement,
    TemperatureViolation,
    ThermalReviewReport,
)


@dataclass(frozen=True, slots=True)
class ThermalInputs:
    channel: MeasuredChannelEvidence
    capture_source: ProjectModelCapture[TemperatureCapture]
    requirement_source: OptionalProjectModelRead[TemperatureRequirement]
    issues: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ThermalReviewFreshnessEvidence:
    """Selected thermal inputs and exact staged artifacts for one publication."""

    root: Path
    project_id: str
    measured_receipt: Path
    capture_file: Path
    requirement_file: Path | None
    inputs: ThermalInputs
    publication: StagedReceiptDirectory

    def verify(self) -> None:
        """Recheck selected evidence and the complete serialized receipt."""
        if (
            load_thermal_inputs(
                self.root,
                self.project_id,
                self.measured_receipt,
                self.capture_file,
                self.requirement_file,
            )
            != self.inputs
        ):
            raise ValueError("Thermal source or selected evidence changed during export")

        expected_hashes: dict[str, str] = {}
        if not self.inputs.channel.artifact_issues:
            expected_hashes.update(
                {
                    name: self.inputs.channel.measured.artifacts_sha256[name]
                    for name in RETAINED_MEASUREMENT_ARTIFACTS
                }
            )
        expected_hashes["capture.json"] = self.inputs.capture_source.sha256
        if (
            self.inputs.requirement_source.path is not None
            and self.inputs.requirement_source.sha256 is not None
        ):
            expected_hashes["requirement.json"] = self.inputs.requirement_source.sha256

        report = evaluate_thermal_inputs(self.root, self.publication.output_directory, self.inputs)
        index_bytes = _render_thermal_page(report, self.inputs).encode("utf-8")
        expected_hashes["index.html"] = hashlib.sha256(index_bytes).hexdigest()
        report = report.model_copy(
            update={"artifacts_sha256": freeze_path_digest_inventory(expected_hashes)}
        )
        expected_names = {*expected_hashes, "thermal-review.json"}
        stage = self.publication.staging_directory
        if {path.name for path in stage.iterdir()} != expected_names:
            raise ValueError("Thermal staged receipt contains an unexpected artifact inventory")
        for name, expected_sha256 in expected_hashes.items():
            if digest(stage / name) != expected_sha256:
                raise ValueError(f"Thermal staged artifact changed during export: {name}")
        if (stage / "index.html").read_bytes() != index_bytes:
            raise ValueError("Thermal staged page differs from the captured review")
        if (stage / "thermal-review.json").read_bytes() != model_json_bytes(report):
            raise ValueError("Thermal staged report differs from the captured review")


def load_thermal_inputs(
    root: Path,
    project_id: str,
    measured_receipt: Path,
    capture_file: Path,
    requirement_file: Path | None,
) -> ThermalInputs:
    capture_source = read_project_model(root, project_id, capture_file, TemperatureCapture)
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
        root, project_id, requirement_file, TemperatureRequirement
    )
    requirement = requirement_source.model
    issues = list(requirement_source.issues)
    if requirement is not None and requirement.project_id != project_id:
        requirement_source = requirement_source.invalidated(
            "Requirement identifies a different project."
        )
        requirement = None
        issues = list(requirement_source.issues)
    issues.extend(channel.issues)
    return ThermalInputs(
        channel=channel,
        capture_source=capture_source,
        requirement_source=requirement_source,
        issues=tuple(issues),
    )


def evaluate_thermal_inputs(
    root: Path, directory: Path, inputs: ThermalInputs
) -> ThermalReviewReport:
    """Apply exact Celsius sample limits only for matching source and conditions."""
    channel = inputs.channel
    capture = inputs.capture_source.model
    requirement = inputs.requirement_source.model
    issues = list(inputs.issues)
    source_matches = (
        channel.measured.source == capture.source_csv
        and channel.measured.source_sha256 == capture.source_sha256
    )
    if not channel.source_current or not source_matches or channel.artifact_issues:
        status = "STALE"
    elif channel.measured.status != "PASS" or not channel.values:
        status = "UNSUPPORTED"
    elif capture.kind != "temperature_envelope":
        status = "UNSUPPORTED"
        issues.append(f"Measurement kind {capture.kind!r} has no thermal review.")
    elif requirement is None or requirement.limit is None:
        status = "NO_LIMIT"
        if requirement is not None:
            issues.append("Requirement has no authored temperature limit.")
    elif (
        requirement.kind != "temperature_envelope"
        or requirement.test_id != capture.test_id
        or requirement.channel != capture.channel
    ):
        status = "NO_LIMIT"
        issues.append("Selected requirement does not cover this test and channel.")
    elif capture.unit != "degC" or requirement.unit != "degC" or channel.measured_unit != "degC":
        status = "UNIT_MISMATCH"
        issues.append(
            "Capture, measured channel, and requirement must all declare degC; no conversion is inferred."
        )
    elif dict(capture.conditions) != dict(requirement.conditions):
        status = "CONDITION_MISMATCH"
        issues.append("Capture conditions differ from the authored requirement conditions.")
    else:
        status = "PASS"

    violation_count = 0
    first_violation: TemperatureViolation | None = None
    limit = requirement.limit if requirement is not None and status in {"PASS", "FAIL"} else None
    if limit is not None:
        for index, (time, value) in enumerate(zip(channel.times, channel.values, strict=True)):
            if (limit.minimum_deg_c is not None and value < limit.minimum_deg_c) or (
                limit.maximum_deg_c is not None and value > limit.maximum_deg_c
            ):
                violation_count += 1
                if first_violation is None:
                    first_violation = TemperatureViolation(
                        sample_index=index, time_seconds=time, temperature_deg_c=value
                    )
        if violation_count:
            status = "FAIL"
            issues.append(
                f"{violation_count} retained sample(s) exceed the authored thermal envelope."
            )

    return ThermalReviewReport(
        status=status,
        project_id=capture.project_id,
        measured_receipt=channel.measured_path.relative_to(root).as_posix(),
        measured_receipt_sha256=channel.measured_sha256,
        capture_path=inputs.capture_source.path.relative_to(root).as_posix(),
        capture_sha256=inputs.capture_source.sha256,
        requirement_path=None
        if inputs.requirement_source.path is None
        else inputs.requirement_source.path.relative_to(root).as_posix(),
        requirement_sha256=inputs.requirement_source.sha256,
        requirement_state=inputs.requirement_source.state,
        capture=capture,
        requirement=requirement,
        source_current=channel.source_current,
        source_freshness=channel.source_freshness,
        source_sha256=capture.source_sha256,
        samples=len(channel.values),
        measured_unit=channel.measured_unit,
        observed_min_deg_c=min(channel.values) if channel.values else None,
        observed_max_deg_c=max(channel.values) if channel.values else None,
        violation_count=violation_count,
        first_violation=first_violation,
        issues=tuple(issues),
        output_directory=str(directory),
    )


def _render_thermal_page(report: ThermalReviewReport, inputs: ThermalInputs) -> str:
    """Render one page from the same captured samples and authored limit as its report."""
    applicable_limit = (
        inputs.requirement_source.model.limit
        if inputs.requirement_source.model is not None and report.status in {"PASS", "FAIL"}
        else None
    )
    plot = render_measured_envelope_plot(
        "temperature over time",
        inputs.channel.measured_unit or "unknown",
        inputs.channel.times,
        inputs.channel.values,
        applicable_limit.minimum_deg_c if applicable_limit is not None else None,
        applicable_limit.maximum_deg_c if applicable_limit is not None else None,
    )
    return render_thermal_review(report, plot, not inputs.channel.artifact_issues)


def build_thermal_review(
    root: Path,
    project_id: str,
    measured_receipt: Path,
    capture_file: Path,
    requirement_file: Path | None = None,
    output: Path | None = None,
) -> ThermalReviewReport:
    """Save an offline thermal plot and source-bound result for one measured channel."""
    root = root.resolve()
    target = output or Path("build/thermal-review") / f"{project_id}-{uuid4().hex[:12]}"

    def capture(publication: StagedReceiptDirectory) -> ThermalReviewFreshnessEvidence:
        inputs = load_thermal_inputs(
            root, project_id, measured_receipt, capture_file, requirement_file
        )
        return ThermalReviewFreshnessEvidence(
            root=root,
            project_id=project_id,
            measured_receipt=measured_receipt,
            capture_file=capture_file,
            requirement_file=requirement_file,
            inputs=inputs,
            publication=publication,
        )

    with staged_source_bound_receipt_from_factory(root, project_id, target, capture) as (
        publication,
        evidence,
    ):
        inputs = evidence.inputs
        report = evaluate_thermal_inputs(root, publication.output_directory, inputs)
        files: dict[str, str] = {}
        if not inputs.channel.artifact_issues:
            for name in RETAINED_MEASUREMENT_ARTIFACTS:
                shutil.copy2(
                    inputs.channel.measured_path.parent / name,
                    publication.staging_directory / name,
                )
                files[name] = digest(publication.staging_directory / name)
                if files[name] != inputs.channel.measured.artifacts_sha256[name]:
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
        index.write_text(_render_thermal_page(report, inputs), encoding="utf-8")
        files["index.html"] = digest(index)
        report = report.model_copy(update={"artifacts_sha256": freeze_path_digest_inventory(files)})
        write_model(publication.staging_directory / "thermal-review.json", report)
    return report
