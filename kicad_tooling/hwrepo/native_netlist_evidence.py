"""Identity of the saved native summary and its netlist export evidence."""

from __future__ import annotations

import hashlib
from pathlib import Path

from .command_evidence_models import CommandEvidence
from .contracts import read_model
from .evidence import digest, evidence_path
from .model_primitives import Digest
from .native_netlist_evidence_models import (
    BoundNativeNetlistEvidence,
    NativeNetlistCapture,
    NativeNetlistEvidenceIdentity,
    NativeNetlistObservation,
)
from .native_project_validation_models import ValidationSummary
from .native_report_parsing import read_netlist_bytes
from .native_summary_binding import validate_native_summary_binding
from .project_configuration_sources import ProjectConfigurationSources
from .project_source_hashes import hash_project_sources as hashes
from .release_contract_models import EvidenceFile


def capture_native_netlist(path: Path) -> NativeNetlistCapture:
    """Capture exact netlist XML bytes and their content digest once."""
    resolved = path.resolve()
    content = resolved.read_bytes()
    return NativeNetlistCapture(
        path=resolved,
        content=content,
        sha256=hashlib.sha256(content).hexdigest(),
    )


def native_netlist_capture_matches(capture: NativeNetlistCapture) -> bool:
    """Check whether the captured bytes still name the current artifact."""
    try:
        return digest(capture.path) == capture.sha256
    except OSError:
        return False


def capture_native_netlist_observation(
    path: Path, *, expected_sha256: Digest | None = None
) -> NativeNetlistObservation:
    """Parse one netlist capture while retaining the bytes and digest it came from."""
    capture = capture_native_netlist(path)
    if expected_sha256 is not None and capture.sha256 != expected_sha256:
        raise ValueError("Native netlist differs from the artifact captured by its summary")
    return NativeNetlistObservation(
        capture=capture,
        netlist=read_netlist_bytes(capture.content),
    )


def capture_native_netlist_evidence(native_summary: Path) -> NativeNetlistEvidenceIdentity:
    """Hash the summary and the two native export artifacts it references."""
    summary = native_summary / "summary.json" if native_summary.is_dir() else native_summary
    return NativeNetlistEvidenceIdentity(
        summary_sha256=digest(summary),
        netlist_sha256=digest(summary.parent / "netlist.xml"),
        command_sha256=digest(summary.parent / "netlist.command.json"),
    )


def native_netlist_evidence_matches(
    native_summary: Path, expected: NativeNetlistEvidenceIdentity | None
) -> bool:
    """Treat missing or changed native files as nonmatching evidence."""
    if expected is None:
        return False
    try:
        return capture_native_netlist_evidence(native_summary) == expected
    except OSError:
        return False


def validate_native_netlist_export(
    summary_path: Path, summary: ValidationSummary, identity: NativeNetlistEvidenceIdentity
) -> None:
    """Validate the native export check and the exact retained command bytes."""
    check = summary.checks.get("netlist")
    if check is None or check.status == "NOT_RUN" or check.returncode != 0:
        raise ValueError("Native netlist export was not executed successfully")
    if summary.artifacts_sha256.get("netlist.xml") != identity.netlist_sha256:
        raise ValueError("Native netlist bytes differ from the summary artifact hash")
    if summary.artifacts_sha256.get("netlist.command.json") != identity.command_sha256:
        raise ValueError("Native netlist command evidence differs from the summary artifact hash")
    command = read_model(summary_path.parent / "netlist.command.json", CommandEvidence)
    if command.returncode != 0 or command.error is not None:
        raise ValueError("Native netlist command evidence records a failed export")


def read_bound_native_netlist(
    root: Path,
    reference: EvidenceFile,
    configuration_sources: ProjectConfigurationSources,
) -> BoundNativeNetlistEvidence:
    """Read a netlist only when its summary, command and source identity agree."""
    root = root.resolve()
    configuration_sources.require_current(root, label="Native netlist project configuration")
    config = configuration_sources.config
    source_hashes = hashes(root, config.source_roots)
    summary_path = evidence_path(root, reference)
    identity = capture_native_netlist_evidence(summary_path)
    if identity.summary_sha256 != reference.sha256:
        raise ValueError("Native summary changed while binding netlist evidence")
    summary = read_model(summary_path, ValidationSummary)
    validate_native_summary_binding(
        summary,
        config,
        source_hashes,
        configuration_sources.toolchains_catalog_source,
    )
    validate_native_netlist_export(summary_path, summary, identity)
    observation = capture_native_netlist_observation(
        summary_path.parent / "netlist.xml",
        expected_sha256=identity.netlist_sha256,
    )
    observed = observation.netlist
    if not observed.components:
        raise ValueError("Native netlist contains no component records")
    if not native_netlist_capture_matches(
        observation.capture
    ) or not native_netlist_evidence_matches(summary_path, identity):
        raise ValueError("Native netlist evidence changed while reading the validation summary")
    configuration_sources.require_current(root, label="Native netlist project configuration")
    if hashes(root, config.source_roots) != source_hashes:
        raise ValueError("Declared project source changed while reading native netlist evidence")
    return BoundNativeNetlistEvidence(
        project_id=config.project_id,
        source_hashes=source_hashes,
        summary=summary,
        observed=observed,
        identity=identity,
    )
