"""Join a retained board GLB with a project-authored adjacent assembly model."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from .artifact_access import artifact_file, read_regular_bytes
from .assembly_review_html import render_assembly_review
from .assembly_review_models import AssemblyPlacementContract, AssemblyReviewReport
from .contract_coach import receipt_directory_path
from .contracts import StableFileRead, model_json_bytes, parse_model_text, repo_path
from .evidence import digest
from .model_primitives import Digest, RepositoryPath
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .project_source_hashes import hash_project_sources as hashes
from .report_receipt_access import (
    bind_report_receipt_directory,
    read_report_receipt,
    selected_report_receipt_path,
)
from .source_bound_receipt_publication import (
    StagedReceiptDirectory,
    staged_source_bound_receipt_from_factory,
)
from .source_state_models import SourceHashInventory, freeze_path_digest_inventory
from .three_d_glb import GlbInfo, inspect_glb_bytes
from .three_d_models import ThreeDReport

_MAX_GLB = 64 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class AssemblyContractCapture:
    """Project-owned assembly contract identity paired with one stable file read."""

    path: Path
    repository_path: RepositoryPath
    file_read: StableFileRead
    sha256: Digest

    def __post_init__(self) -> None:
        if len(self.file_read.content) != self.file_read.stat_result.st_size:
            raise ValueError("Assembly contract bytes differ from the captured file size")
        if hashlib.sha256(self.file_read.content).hexdigest() != self.sha256:
            raise ValueError("Assembly contract bytes differ from the captured source digest")

    @property
    def content(self) -> bytes:
        return self.file_read.content


@dataclass(frozen=True, slots=True)
class AssemblyGlbCapture:
    """Stable GLB bytes, digest, and structural inspection from one source read."""

    path: Path
    file_read: StableFileRead
    sha256: Digest
    inspection: GlbInfo | None = field(init=False)

    def __post_init__(self) -> None:
        if len(self.file_read.content) != self.file_read.stat_result.st_size:
            raise ValueError("Assembly GLB bytes differ from the captured file size")
        if hashlib.sha256(self.file_read.content).hexdigest() != self.sha256:
            raise ValueError("Assembly GLB bytes differ from the captured source digest")
        object.__setattr__(self, "inspection", inspect_glb_bytes(self.file_read.content))

    @property
    def content(self) -> bytes:
        return self.file_read.content


def _capture_glb(path: Path) -> AssemblyGlbCapture:
    file_read = read_regular_bytes(path, maximum=_MAX_GLB)
    return AssemblyGlbCapture(
        path=path,
        file_read=file_read,
        sha256=hashlib.sha256(file_read.content).hexdigest(),
    )


@dataclass(frozen=True, slots=True)
class AssemblyReviewArtifactBytes:
    """Exact model and viewer bytes selected for the assembly receipt."""

    board_glb: bytes
    enclosure_glb: bytes | None
    viewer_js: bytes
    viewer_license: bytes


@dataclass(frozen=True, slots=True)
class AssemblyReviewFreshnessEvidence:
    """Captured project inputs and expected bytes for one assembly review receipt."""

    root: Path
    project_id: str
    configuration: ProjectConfigurationSources
    source_hashes: SourceHashInventory
    board_receipt_path: Path
    board_receipt_sha256: str
    board_path: Path
    board_sha256: str
    placement_contract: AssemblyContractCapture
    enclosure_path: Path
    enclosure_sha256: str | None
    artifact_bytes: AssemblyReviewArtifactBytes
    report: AssemblyReviewReport
    publication: StagedReceiptDirectory

    def verify(self) -> None:
        """Revalidate selected inputs and every staged report artifact."""
        if (
            self.configuration.project.id != self.project_id
            or self.report.project_id != self.project_id
        ):
            raise ValueError("Assembly review receipt belongs to another project")
        self.configuration.require_current(self.root, label="Assembly review configuration")
        if hashes(self.root, self.configuration.config.source_roots) != self.source_hashes:
            raise ValueError("Project source or configuration changed during assembly export")
        if (
            digest(self.board_receipt_path) != self.board_receipt_sha256
            or digest(self.placement_contract.path) != self.placement_contract.sha256
        ):
            raise ValueError("Selected 3D receipt or placement contract changed during export")
        if digest(self.board_path) != self.board_sha256:
            raise ValueError("Retained board GLB changed during assembly export")
        if self.enclosure_sha256 is None:
            if self.enclosure_path.exists():
                raise ValueError("Declared enclosure GLB appeared during assembly export")
        elif digest(self.enclosure_path) != self.enclosure_sha256:
            raise ValueError("Enclosure GLB changed during assembly export")

        output = self.publication.output_directory
        stage = self.publication.staging_directory
        if self.report.output_directory != str(output):
            raise ValueError("Assembly review report does not name its final receipt directory")
        if (
            self.report.source_hashes != self.source_hashes
            or self.report.board_receipt
            != self.board_receipt_path.relative_to(self.root).as_posix()
            or self.report.board_receipt_sha256 != self.board_receipt_sha256
            or self.report.placement_contract != self.placement_contract.repository_path
            or self.report.placement_contract_sha256 != self.placement_contract.sha256
            or self.report.board_glb_sha256 != self.board_sha256
            or self.report.enclosure_sha256 != self.enclosure_sha256
        ):
            raise ValueError("Assembly review report does not match captured source identities")

        expected_hashes = {
            "board.glb": hashlib.sha256(self.artifact_bytes.board_glb).hexdigest(),
            "viewer.js": hashlib.sha256(self.artifact_bytes.viewer_js).hexdigest(),
            "viewer-license.txt": hashlib.sha256(self.artifact_bytes.viewer_license).hexdigest(),
        }
        if self.artifact_bytes.enclosure_glb is not None:
            expected_hashes["enclosure.glb"] = hashlib.sha256(
                self.artifact_bytes.enclosure_glb
            ).hexdigest()
        page_bytes = render_assembly_review(
            self.report,
            self.artifact_bytes.board_glb,
            self.artifact_bytes.enclosure_glb,
        ).encode("utf-8")
        expected_hashes["index.html"] = hashlib.sha256(page_bytes).hexdigest()
        expected_artifacts = freeze_path_digest_inventory(expected_hashes)
        if self.report.artifacts_sha256 != expected_artifacts:
            raise ValueError("Assembly review report has another artifact inventory")

        expected_names = {*expected_artifacts, "assembly-review.json"}
        staged_files = {path.name: path for path in stage.iterdir()}
        if set(staged_files) != expected_names or any(
            path.is_symlink() or not path.is_file() for path in staged_files.values()
        ):
            raise ValueError("Assembly review staged receipt has an unexpected artifact inventory")
        for name, expected_sha256 in expected_artifacts.items():
            if digest(stage / name) != expected_sha256:
                raise ValueError(f"Assembly review staged artifact changed: {name}")
        if (stage / "index.html").read_bytes() != page_bytes:
            raise ValueError("Assembly review staged page differs from the captured report")
        if (stage / "assembly-review.json").read_bytes() != model_json_bytes(self.report):
            raise ValueError("Assembly review staged report differs from the captured result")


def capture_assembly_contract(
    root: Path, project_directory: Path, selected: Path, *, label: str = "Placement"
) -> AssemblyContractCapture:
    root = root.resolve()
    try:
        relative = selected.relative_to(root) if selected.is_absolute() else selected
    except ValueError as exc:
        raise ValueError(f"Select a project-owned {label.lower()} contract") from exc
    path = repo_path(root, relative.as_posix())
    if (
        not path.is_relative_to(project_directory)
        or "build" in path.relative_to(project_directory).parts
        or path.suffix != ".json"
    ):
        raise ValueError(f"{label} contract must be JSON inside the selected project")
    file_read = read_regular_bytes(path, maximum=1024 * 1024)
    return AssemblyContractCapture(
        path=path,
        repository_path=path.relative_to(root).as_posix(),
        file_read=file_read,
        sha256=hashlib.sha256(file_read.content).hexdigest(),
    )


def selected_assembly_contract(
    root: Path, project_directory: Path, selected: Path, *, label: str = "Placement"
) -> tuple[Path, bytes]:
    """Compatibility adapter returning the selected contract path and bytes."""
    capture = capture_assembly_contract(root, project_directory, selected, label=label)
    return capture.path, capture.content


def _verified_board(
    root: Path, receipt_path: Path, receipt: ThreeDReport, current: SourceHashInventory
) -> AssemblyGlbCapture:
    if (
        receipt.mode != "generate"
        or receipt.board is None
        or dict(receipt.source_sha256) != current
        or not bind_report_receipt_directory(
            root, receipt.run_directory, receipt_path.parent
        ).matches
    ):
        raise ValueError("Board 3D receipt is not bound to the selected current source")
    expected = receipt.artifacts_sha256.get("board.glb")
    if expected is None:
        raise ValueError("Board 3D receipt has no retained GLB")
    path = artifact_file(root, (receipt_path.parent / "board.glb").relative_to(root).as_posix())
    capture = _capture_glb(path)
    if capture.sha256 != expected:
        raise ValueError("Retained board GLB changed")
    info = capture.inspection
    if info is None or not info.offline or not info.has_position_primitive:
        raise ValueError("Retained board GLB is invalid, empty or has external resources")
    return capture


def build_assembly_review(
    root: Path,
    project_id: str,
    board_receipt: Path,
    placement_contract: Path,
    output: Path | None = None,
    *,
    project_configuration_sources: ProjectConfigurationSources | None = None,
) -> AssemblyReviewReport:
    """Create an offline visual overlay without claiming geometry or clearance checks."""
    root = root.resolve()
    if project_configuration_sources is None:
        project_configuration_sources = capture_project_configuration_by_id(root, project_id)
    if project_configuration_sources.project.id != project_id:
        raise ValueError("Assembly review configuration belongs to another project")
    config = project_configuration_sources.config
    project_configuration_sources.require_current(root, label="Assembly review configuration")
    current = hashes(root, config.source_roots)
    board_source = Path(config.project).with_suffix(".kicad_pcb").as_posix()
    if board_source not in current:
        raise ValueError("Selected project has no current PCB source")
    receipt_path = selected_report_receipt_path(root, board_receipt, "visualization.json")
    board_receipt_capture = read_report_receipt(receipt_path, ThreeDReport)
    receipt = board_receipt_capture.report
    receipt_sha = board_receipt_capture.sha256
    if (
        receipt.project_id != project_id
        or receipt.board != board_source
        or receipt.toolchain_id != config.toolchain_id
        or receipt.kicad_version != config.kicad_version
    ):
        raise ValueError("Board 3D receipt identifies another project, board or toolchain")
    board_glb_capture = _verified_board(root, receipt_path, receipt, current)
    project_directory = repo_path(root, project_configuration_sources.entry.source.path).parent
    contract_capture = capture_assembly_contract(root, project_directory, placement_contract)
    contract = parse_model_text(contract_capture.content.decode("utf-8"), AssemblyPlacementContract)
    if contract.project_id != project_id or contract.board_glb_sha256 != board_glb_capture.sha256:
        raise ValueError("Placement contract does not bind the selected board GLB")
    placement_sha = contract_capture.sha256
    enclosure_path = repo_path(root, contract.enclosure_model)
    if "build" in enclosure_path.relative_to(root).parts:
        raise ValueError("Enclosure model must be project-owned source, not a generated receipt")
    enclosure_bytes: bytes | None = None
    actual_enclosure_sha: str | None = None
    issues: list[str] = []
    if not enclosure_path.is_file():
        issues.append("Declared enclosure GLB is missing.")
    else:
        enclosure_capture = _capture_glb(enclosure_path)
        actual_enclosure_sha = enclosure_capture.sha256
        if enclosure_capture.sha256 != contract.enclosure_sha256:
            issues.append("Enclosure GLB differs from the project-authored hash.")
        else:
            info = enclosure_capture.inspection
            if info is None or not info.offline or not info.has_position_primitive:
                issues.append("Enclosure GLB is invalid, empty or has external resources.")
            else:
                enclosure_bytes = enclosure_capture.content
    if contract.placement is None:
        issues.append("No enclosure-to-board placement is declared.")
    if receipt.status != "PASS":
        issues.append("Selected board 3D export did not finish with PASS.")
    if receipt.models is None or receipt.models.status != "READY":
        issues.append("Board model coverage needs review in the selected 3D receipt.")
    ready = enclosure_bytes is not None and contract.placement is not None
    if not ready:
        issues.append("Combined placement is unavailable; only the board model is displayed.")

    def verify_inputs() -> None:
        project_configuration_sources.require_current(
            root,
            label="Assembly review configuration",
        )
        if hashes(root, config.source_roots) != current:
            raise ValueError("Project source or configuration changed during assembly export")
        if digest(receipt_path) != receipt_sha or digest(contract_capture.path) != placement_sha:
            raise ValueError("Selected 3D receipt or placement contract changed during export")
        if digest(board_glb_capture.path) != board_glb_capture.sha256:
            raise ValueError("Retained board GLB changed during assembly export")
        if actual_enclosure_sha is not None and digest(enclosure_path) != actual_enclosure_sha:
            raise ValueError("Enclosure GLB changed during assembly export")
        if actual_enclosure_sha is None and enclosure_path.exists():
            raise ValueError("Declared enclosure GLB appeared during assembly export")

    verify_inputs()
    target = output or Path("build/assembly-review") / f"{project_id}-{uuid4().hex[:12]}"
    asset = Path(__file__).parent / "assets"
    artifact_bytes = AssemblyReviewArtifactBytes(
        board_glb=board_glb_capture.content,
        enclosure_glb=enclosure_bytes,
        viewer_js=(asset / "three_d_viewer.js").read_bytes(),
        viewer_license=(asset / "threejs-LICENSE.txt").read_bytes(),
    )
    final_directory = receipt_directory_path(root, target)
    report = AssemblyReviewReport(
        project_id=project_id,
        status=(
            "INCOMPLETE"
            if not ready
            else "REVIEW"
            if receipt.status != "PASS"
            or receipt.models is None
            or receipt.models.status != "READY"
            else "READY"
        ),
        board_receipt=receipt_path.relative_to(root).as_posix(),
        board_receipt_sha256=receipt_sha,
        placement_contract=contract_capture.repository_path,
        placement_contract_sha256=placement_sha,
        board_glb_sha256=board_glb_capture.sha256,
        enclosure_model=contract.enclosure_model,
        enclosure_expected_sha256=contract.enclosure_sha256,
        enclosure_sha256=actual_enclosure_sha,
        board_frame=contract.board_frame,
        board_unit=contract.board_unit,
        enclosure_frame=contract.enclosure_frame,
        enclosure_unit=contract.enclosure_unit,
        placement=contract.placement,
        source_hashes=current,
        model_status=receipt.models.status if receipt.models is not None else "NOT_RECORDED",
        assembly_variant=receipt.assembly_variant,
        issues=tuple(issues),
        output_directory=str(final_directory),
    )
    verify_inputs()
    index_bytes = render_assembly_review(
        report,
        artifact_bytes.board_glb,
        artifact_bytes.enclosure_glb,
    ).encode("utf-8")
    artifact_hashes = {
        "board.glb": hashlib.sha256(artifact_bytes.board_glb).hexdigest(),
        "viewer.js": hashlib.sha256(artifact_bytes.viewer_js).hexdigest(),
        "viewer-license.txt": hashlib.sha256(artifact_bytes.viewer_license).hexdigest(),
        "index.html": hashlib.sha256(index_bytes).hexdigest(),
    }
    if artifact_bytes.enclosure_glb is not None:
        artifact_hashes["enclosure.glb"] = hashlib.sha256(artifact_bytes.enclosure_glb).hexdigest()
    report = report.model_copy(
        update={"artifacts_sha256": freeze_path_digest_inventory(artifact_hashes)}
    )
    report_bytes = model_json_bytes(report)

    def evidence_factory(
        publication: StagedReceiptDirectory,
    ) -> AssemblyReviewFreshnessEvidence:
        return AssemblyReviewFreshnessEvidence(
            root=root,
            project_id=project_id,
            configuration=project_configuration_sources,
            source_hashes=current,
            board_receipt_path=receipt_path,
            board_receipt_sha256=receipt_sha,
            board_path=board_glb_capture.path,
            board_sha256=board_glb_capture.sha256,
            placement_contract=contract_capture,
            enclosure_path=enclosure_path,
            enclosure_sha256=actual_enclosure_sha,
            artifact_bytes=artifact_bytes,
            report=report,
            publication=publication,
        )

    with staged_source_bound_receipt_from_factory(root, project_id, target, evidence_factory) as (
        publication,
        _evidence,
    ):
        stage = publication.staging_directory
        (stage / "board.glb").write_bytes(artifact_bytes.board_glb)
        if artifact_bytes.enclosure_glb is not None:
            (stage / "enclosure.glb").write_bytes(artifact_bytes.enclosure_glb)
        (stage / "viewer.js").write_bytes(artifact_bytes.viewer_js)
        (stage / "viewer-license.txt").write_bytes(artifact_bytes.viewer_license)
        (stage / "index.html").write_bytes(index_bytes)
        (stage / "assembly-review.json").write_bytes(report_bytes)
    return report
