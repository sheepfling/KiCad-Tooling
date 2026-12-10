"""Resolve authored harness terminals to exact project-local native PCB pads."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal, TypedDict

from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .product_harness_observation_models import (
    ProductHarnessEndpointObservation,
    ProductHarnessProjectEvidence,
)
from .product_models import Terminal
from .product_visual_models import ProductVisualInstance


class _EndpointFields(TypedDict):
    harness_id: str
    connection_id: str
    endpoint: Literal["from", "to"]
    terminal_id: str
    instance: str | None
    pin: str | None


def _project_binding(
    terminal: Terminal,
    instances: Sequence[ProductVisualInstance],
) -> tuple[str | None, str | None, str | None]:
    """Resolve the nearest product instance with a project ID and one local board ref."""
    prefixes = [
        instance
        for instance in instances
        if instance.project_id is not None
        and (
            not instance.path
            or terminal.instance == instance.path
            or terminal.instance.startswith(f"{instance.path}.")
        )
    ]
    if not prefixes:
        return None, None, "The authored terminal has no project-backed assembly instance."
    longest = max(len(item.path) for item in prefixes)
    owners = [item for item in prefixes if len(item.path) == longest]
    project_ids = {item.project_id for item in owners}
    if len(project_ids) != 1:
        return None, None, "The authored terminal is under ambiguous project ownership."
    owner = owners[0]
    if terminal.instance == owner.path:
        return (
            owner.project_id,
            None,
            "The terminal points to a project assembly, not a board reference.",
        )
    local_reference = terminal.instance[len(owner.path) + 1 :] if owner.path else terminal.instance
    if not local_reference or "." in local_reference:
        return (
            owner.project_id,
            None,
            "The terminal path has an ambiguous project-local board reference mapping.",
        )
    return owner.project_id, local_reference, None


def resolve_product_harness_endpoint(
    *,
    harness_id: str,
    connection_id: str,
    side: Literal["from", "to"],
    terminal_id: str,
    terminal: Terminal | None,
    instances: Sequence[ProductVisualInstance],
    project_evidence: Mapping[str, ProductHarnessProjectEvidence],
    snapshots: Mapping[str, PcbConnectivitySnapshot],
) -> ProductHarnessEndpointObservation:
    """Keep unresolved cases explicit and emit a net only for a unique exact pad."""
    if terminal is None:
        return ProductHarnessEndpointObservation(
            harness_id=harness_id,
            connection_id=connection_id,
            endpoint=side,
            terminal_id=terminal_id,
            status="MISSING_TERMINAL",
            issue="The authored connection refers to a missing terminal record.",
        )
    base: _EndpointFields = {
        "harness_id": harness_id,
        "connection_id": connection_id,
        "endpoint": side,
        "terminal_id": terminal.id,
        "instance": terminal.instance,
        "pin": terminal.pin,
    }
    if terminal.kind.value != "electrical":
        return ProductHarnessEndpointObservation(
            **base,
            status="UNRESOLVED_INSTANCE",
            issue="An electrical harness connection refers to a non-electrical terminal.",
        )
    project_id, board_reference, binding_issue = _project_binding(terminal, instances)
    if project_id is None:
        return ProductHarnessEndpointObservation(
            **base,
            status="EXTERNAL",
            issue=binding_issue,
        )
    project_identity = project_evidence.get(project_id)
    if project_identity is None:
        return ProductHarnessEndpointObservation(
            **base,
            project_id=project_id,
            status="PROJECT_MISSING",
            issue="Project identity is not present in this product view.",
        )
    if binding_issue is not None:
        return ProductHarnessEndpointObservation(
            **base,
            project_id=project_id,
            status="AMBIGUOUS" if "ambiguous" in binding_issue else "UNRESOLVED_INSTANCE",
            issue=binding_issue,
        )
    if project_identity.status != "CURRENT":
        endpoint_status: Literal[
            "PROJECT_MISSING",
            "NOT_BOARD_PROJECT",
            "NO_RECEIPT",
            "STALE",
            "UNKNOWN",
            "UNAVAILABLE",
            "UNREVIEWED",
            "PROJECT_MISMATCH",
        ]
        if project_identity.status == "MISSING_PROJECT":
            endpoint_status = "PROJECT_MISSING"
        elif project_identity.status == "NOT_BOARD_PROJECT":
            endpoint_status = "NOT_BOARD_PROJECT"
        elif project_identity.status == "NOT_PROVIDED":
            endpoint_status = "NO_RECEIPT"
        elif project_identity.status == "STALE":
            endpoint_status = "STALE"
        elif project_identity.status == "UNKNOWN":
            endpoint_status = "UNKNOWN"
        elif project_identity.status == "UNAVAILABLE":
            endpoint_status = "UNAVAILABLE"
        elif project_identity.status == "UNREVIEWED":
            endpoint_status = "UNREVIEWED"
        elif project_identity.status == "PROJECT_MISMATCH":
            endpoint_status = "PROJECT_MISMATCH"
        else:
            endpoint_status = "UNAVAILABLE"
        return ProductHarnessEndpointObservation(
            **base,
            project_id=project_id,
            board_reference=board_reference,
            status=endpoint_status,
            snapshot_sha256=project_identity.pcb_snapshot_sha256,
            issue=project_identity.issue,
        )
    snapshot = snapshots.get(project_id)
    if snapshot is None or project_identity.pcb_snapshot_sha256 is None:
        return ProductHarnessEndpointObservation(
            **base,
            project_id=project_id,
            board_reference=board_reference,
            status="UNREVIEWED",
            issue="Current receipt has no typed native PCB connectivity snapshot.",
        )
    pad_reference = f"{board_reference}.{terminal.pin}"
    matches = [item for item in snapshot.pads if item.pad.casefold() == pad_reference.casefold()]
    if len(matches) > 1:
        return ProductHarnessEndpointObservation(
            **base,
            project_id=project_id,
            board_reference=board_reference,
            pad_reference=pad_reference,
            snapshot_sha256=project_identity.pcb_snapshot_sha256,
            status="AMBIGUOUS",
            issue="More than one native pad has the exact project-local reference and pin.",
        )
    if not matches:
        return ProductHarnessEndpointObservation(
            **base,
            project_id=project_id,
            board_reference=board_reference,
            pad_reference=pad_reference,
            snapshot_sha256=project_identity.pcb_snapshot_sha256,
            status="PAD_MISSING",
            issue="The current native snapshot has no exact pad reference for this terminal.",
        )
    pad = matches[0]
    return ProductHarnessEndpointObservation(
        **base,
        project_id=project_id,
        board_reference=board_reference,
        pad_reference=pad.pad,
        net=pad.net,
        snapshot_sha256=project_identity.pcb_snapshot_sha256,
        status="OBSERVED" if pad.net is not None else "NO_NET",
        issue=None if pad.net is not None else "The native pad is present but has no assigned net.",
    )
