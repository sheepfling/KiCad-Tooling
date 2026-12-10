"""Typed outcomes for executed, skipped, and failed CI checks."""

from __future__ import annotations

from typing import Literal

from .model_primitives import NonEmptyText, StrictModel


class UnitTestReport(StrictModel):
    status: Literal["PASS", "FAIL"]
    returncode: int


class SkippedCheck(StrictModel):
    status: Literal["NOT_RUN"] = "NOT_RUN"
    reason: NonEmptyText


class FailedCheck(StrictModel):
    status: Literal["FAIL"] = "FAIL"
    error: NonEmptyText
