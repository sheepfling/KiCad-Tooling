"""Typed version assessment emitted by the native toolchain service."""

from __future__ import annotations

from typing import Literal

from .model_primitives import Identifier, NonEmptyText, StrictModel


class ToolchainAssessment(StrictModel):
    toolchain_id: Identifier
    expected_version: NonEmptyText
    observed_version: NonEmptyText | None
    desktop_editing_allowed: bool
    status: Literal["PASS", "FAIL"]
    next_action: NonEmptyText
