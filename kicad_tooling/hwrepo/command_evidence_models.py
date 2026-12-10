"""Typed records for captured subprocess execution."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, TypeAlias

from pydantic import PlainSerializer

from .model_primitives import Identifier, NonEmptyText, StrictModel


class CommandEvidence(StrictModel):
    """Exit result and captured streams for one recorded command invocation."""

    argv: tuple[NonEmptyText, ...]
    started_utc: NonEmptyText
    returncode: int
    stdout: str = ""
    stderr: str = ""
    error: str | None = None


def command_evidence_for_timeout(
    argv: tuple[str, ...],
    started_utc: str,
    *,
    stdout: str | bytes | None,
    stderr: str | bytes | None,
    error: str,
) -> CommandEvidence:
    """Retain timeout as its own exit state and preserve any captured output."""

    def decode(value: str | bytes | None) -> str:
        return value.decode("utf-8", errors="replace") if isinstance(value, bytes) else value or ""

    return CommandEvidence(
        argv=argv,
        started_utc=started_utc,
        returncode=124,
        stdout=decode(stdout),
        stderr=decode(stderr),
        error=error,
    )


def serialize_command_evidence_inventory(
    value: Mapping[Identifier, CommandEvidence],
) -> dict[Identifier, CommandEvidence]:
    return dict(value)


CommandEvidenceInventory: TypeAlias = Annotated[
    Mapping[Identifier, CommandEvidence],
    PlainSerializer(
        serialize_command_evidence_inventory,
        return_type=dict[Identifier, CommandEvidence],
        when_used="always",
    ),
]


def freeze_command_evidence_inventory(
    value: Mapping[Identifier, CommandEvidence],
) -> CommandEvidenceInventory:
    """Copy a captured command index into a read-only view."""
    return MappingProxyType(dict(value))
