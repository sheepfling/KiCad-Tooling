"""Typed requests and source-bound results for native component lint fixtures."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from .ci_hosted_native_fixture_models import (
    FixtureSourceEvidence,
    NativeNetlistRunEvidence,
    NativeRunPair,
)
from .hwrepo.design_lint_report_models import DesignLintReport
from .hwrepo.native_erc_report import KiCadErcReport


@dataclass(frozen=True, slots=True)
class ComponentLintFixtureCase:
    """One relative schematic fixture and its exact expected rule subjects."""

    case_id: str
    fixture_path: PurePosixPath
    expected_subjects: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", self.case_id) is None:
            raise ValueError("Component lint fixture case ID is not a safe output name")
        if (
            self.fixture_path.is_absolute()
            or not self.fixture_path.parts
            or ".." in self.fixture_path.parts
            or "\\" in self.fixture_path.as_posix()
            or self.fixture_path.suffix != ".kicad_sch"
        ):
            raise ValueError("Component lint fixture path must be a relative schematic path")
        if any(not subject.strip() for subject in self.expected_subjects):
            raise ValueError("Expected component lint subjects must be non-empty")


@dataclass(frozen=True, slots=True)
class ComponentLintErcRunEvidence:
    """One typed ERC report with its normalized digest and error classification."""

    report: KiCadErcReport
    normalized_sha256: str
    error_types: tuple[str, ...]

    def __post_init__(self) -> None:
        if re.fullmatch(r"[0-9a-f]{64}", self.normalized_sha256) is None:
            raise ValueError("Normalized ERC digest must be a lowercase SHA-256")
        expected_errors = tuple(
            sorted(item.type for item in self.report.violations if item.severity == "error")
        )
        if self.error_types != expected_errors:
            raise ValueError("ERC error types do not match the retained native report")


@dataclass(frozen=True, slots=True)
class ComponentLintFixtureRunEvidence:
    """Netlist, ERC, and lint report produced from one native fixture run."""

    netlist: NativeNetlistRunEvidence
    erc_report: ComponentLintErcRunEvidence
    lint_report: DesignLintReport

    def __post_init__(self) -> None:
        if self.lint_report.netlist_sha256 != self.netlist.netlist_sha256:
            raise ValueError("Component lint report does not match the retained netlist export")


@dataclass(frozen=True, slots=True)
class ComponentLintFixtureEvidence:
    """Source, repeatable native exports, and lint reports for one fixture case."""

    case: ComponentLintFixtureCase
    source: FixtureSourceEvidence
    runs: NativeRunPair[ComponentLintFixtureRunEvidence]

    def __post_init__(self) -> None:
        fixture_parts = self.case.fixture_path.parts
        if tuple(self.source.path.parts[-len(fixture_parts) :]) != fixture_parts:
            raise ValueError("Fixture source identity does not match the case path")
        if self.runs.first.lint_report.project_id != self.runs.repeat.lint_report.project_id:
            raise ValueError("Repeated component lint reports have different project identities")


@dataclass(frozen=True, slots=True)
class ComponentLintFixtureLaneResult:
    """Versioned lane receipt and named evidence for every component fixture."""

    project: str
    kicad_version: str
    image: str
    command_receipt: Path
    command_receipt_sha256: str
    fixtures: tuple[ComponentLintFixtureEvidence, ...]

    def __post_init__(self) -> None:
        if not self.project or not self.kicad_version or not self.image:
            raise ValueError("Component lint fixture lane identity is incomplete")
        if not self.command_receipt.is_absolute():
            raise ValueError("Component lint command receipt must be an absolute path")
        if not self.command_receipt.is_file():
            raise ValueError("Component lint command receipt must exist")
        if re.fullmatch(r"[0-9a-f]{64}", self.command_receipt_sha256) is None:
            raise ValueError("Component lint command receipt digest must be a lowercase SHA-256")
        if (
            hashlib.sha256(self.command_receipt.read_bytes()).hexdigest()
            != self.command_receipt_sha256
        ):
            raise ValueError("Component lint command receipt differs from its recorded digest")
        case_ids = tuple(item.case.case_id for item in self.fixtures)
        if not case_ids or len(set(case_ids)) != len(case_ids):
            raise ValueError("Component lint lane requires distinct fixture cases")
        if any(
            item.runs.first.erc_report.report.kicad_version != self.kicad_version
            or item.runs.repeat.erc_report.report.kicad_version != self.kicad_version
            for item in self.fixtures
        ):
            raise ValueError("Component lint ERC evidence differs from the lane KiCad version")

    def fixture(self, case_id: str) -> ComponentLintFixtureEvidence:
        """Select one named fixture result without exposing a string-keyed map."""
        for item in self.fixtures:
            if item.case.case_id == case_id:
                return item
        raise KeyError(f"Unknown component lint fixture case: {case_id}")
