"""Capture board-stored named-variant presence and its complete source receipt."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from . import pcb_variant_native_command
from .contracts import write_model
from .evidence import digest
from .model_primitives import Digest, RepositoryPath
from .pcb_component_inventory_models import (
    PcbVariantProbeArtifact,
    PcbVariantProbeReceipt,
    PcbVariantProbeRequest,
    PcbVariantProbeSnapshot,
)
from .pcb_variant_capture_freshness import capture_variant_probe_snapshot


@dataclass(frozen=True, slots=True)
class PcbVariantPresenceProbeCapture:
    """Typed probe result with partial identities retained after a failure."""

    receipt: PcbVariantProbeReceipt
    snapshot: PcbVariantProbeSnapshot | None = None
    issue: str | None = None


def capture_variant_presence_probe(
    root: Path,
    output: Path,
    image: str,
    *,
    board_path: RepositoryPath,
    project_path: RepositoryPath,
    source_identity: Mapping[RepositoryPath, Digest],
    variants: tuple[str, ...],
) -> PcbVariantPresenceProbeCapture:
    """Run the probe, validate its response, and retain each artifact identity."""
    receipt = PcbVariantProbeReceipt()
    snapshot: PcbVariantProbeSnapshot | None = None
    try:
        probe_path = output / "native_pcb_variant_probe.py"
        probe_path.write_bytes(Path(__file__).with_name("pcb_variant_probe.py.in").read_bytes())
        request_path = output / "board-variant-request.json"
        probe_request = PcbVariantProbeRequest(
            schema_version="1",
            board_sha256=source_identity[board_path],
            project_sha256=source_identity[project_path],
            variants=variants,
        )
        write_model(request_path, probe_request)
        request_sha256 = _artifact_receipt(request_path, root)
        receipt = PcbVariantProbeReceipt(
            probe=_artifact_receipt(probe_path, root),
            request=request_sha256,
            request_sha256_before_execution=request_sha256.sha256,
        )

        presence_path = output / "board-variants.json"
        command_path = output / "board-variant-probe.command.json"
        command = pcb_variant_native_command.run_variant_native_command(
            root,
            output,
            image,
            "/usr/bin/python3",
            (
                "-I",
                "-B",
                f"/output/{probe_path.name}",
                f"/work/{board_path}",
                f"/output/{request_path.name}",
                f"/output/{presence_path.name}",
            ),
        )
        write_model(command_path, command)
        receipt = receipt.model_copy(update={"command": _artifact_receipt(command_path, root)})
        request_sha256_after_execution = digest(request_path)
        if request_sha256_after_execution != receipt.request_sha256_before_execution:
            receipt = receipt.model_copy(update={"request": _artifact_receipt(request_path, root)})
            raise ValueError(
                "PCB variant probe request changed during native execution "
                f"(expected {receipt.request_sha256_before_execution}, "
                f"observed {request_sha256_after_execution})"
            )
        pcb_variant_native_command.require_variant_export(
            command,
            presence_path,
            ", ".join(variants),
            "PCB variant probe",
        )
        snapshot_capture = capture_variant_probe_snapshot(root, presence_path)
        receipt = receipt.model_copy(update={"snapshot": snapshot_capture.artifact})
        if snapshot_capture.issue is not None:
            raise ValueError(snapshot_capture.issue)
        snapshot = snapshot_capture.snapshot
        if snapshot is None:
            raise ValueError("Native PCB variant presence snapshot has no parsed response")
        if (
            snapshot.board_sha256 != source_identity[board_path]
            or snapshot.project_sha256 != source_identity[project_path]
        ):
            raise ValueError("Native PCB variant probe returned malformed or unbound evidence")
        missing = [item.name for item in snapshot.variants if not item.present_on_board]
        names_match = tuple(item.name for item in snapshot.variants) == variants
        if not names_match or missing:
            if missing:
                raise ValueError(
                    "PCB source does not contain the declared named variant(s) "
                    f"{', '.join(missing)}; refusing to compare a default-variant fallback"
                )
            raise ValueError("Native PCB variant names do not match the project variant list")
    except (OSError, ValueError, TypeError) as exc:
        return PcbVariantPresenceProbeCapture(receipt, snapshot, str(exc))
    return PcbVariantPresenceProbeCapture(receipt, snapshot)


def _artifact_receipt(path: Path, root: Path) -> PcbVariantProbeArtifact:
    """Bind one retained probe artifact path to its current bytes."""
    return PcbVariantProbeArtifact(
        path=path.relative_to(root).as_posix(),
        sha256=digest(path),
    )
