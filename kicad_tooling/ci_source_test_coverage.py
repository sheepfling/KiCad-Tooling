"""Create revision-bound Alphus evidence from the CI pytest JUnit report."""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import tomllib
from collections.abc import Sequence
from pathlib import Path, PurePosixPath
from typing import Literal, TypedDict
from xml.etree import ElementTree

from coverage import CoverageData, CoverageException
from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from kicad_tooling.git import git_output
from kicad_tooling.hwrepo.contracts import repo_path, repo_path_is_within

_REVISION = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_Outcome = Literal["passed", "failed", "skipped", "not_selected"]


class _SourceTestRelationship(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    source: str
    tests: tuple[str, ...]

    @field_validator("source")
    @classmethod
    def validate_source(cls, value: str) -> str:
        if not value:
            raise ValueError("source-test source must be a non-empty path")
        return value

    @field_validator("tests")
    @classmethod
    def validate_tests(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if not values or any(not value for value in values):
            raise ValueError("source-test relationships require non-empty test paths")
        if len(set(values)) != len(values):
            raise ValueError("source-test test paths must be unique per source")
        return values


class _CoveragePolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    evidence_file: str
    relationships: tuple[_SourceTestRelationship, ...]

    @field_validator("evidence_file")
    @classmethod
    def validate_evidence_file(cls, value: str) -> str:
        if not value:
            raise ValueError("source-test evidence_file must be a non-empty path")
        return value

    @model_validator(mode="after")
    def validate_relationships(self) -> _CoveragePolicy:
        if not self.relationships:
            raise ValueError("source-test policy must declare at least one relationship")
        sources = tuple(item.source for item in self.relationships)
        if len(set(sources)) != len(sources):
            raise ValueError("source-test source paths must be unique")
        return self


class _CoverageChecks(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    source_test_coverage: _CoveragePolicy


class _QualityGateConfig(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    checks: _CoverageChecks


class SourceTestObservation(BaseModel):
    """One declared test file and its outcome in this pytest invocation."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    test_path: str
    outcome: _Outcome
    observed_sources: tuple[str, ...]


class SourceTestCoverageEvidence(BaseModel):
    """Alphus source-test evidence bound to one full Git revision."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    revision: str
    complete: bool
    tests: tuple[SourceTestObservation, ...]

    @field_validator("revision")
    @classmethod
    def validate_revision(cls, value: str) -> str:
        if not _REVISION.fullmatch(value):
            raise ValueError("source-test evidence requires a full Git revision")
        return value

    @field_validator("tests")
    @classmethod
    def validate_test_paths(
        cls, values: tuple[SourceTestObservation, ...]
    ) -> tuple[SourceTestObservation, ...]:
        paths = tuple(item.test_path for item in values)
        if not paths or len(set(paths)) != len(paths):
            raise ValueError("source-test observations require unique test paths")
        for path in paths:
            if not path.startswith("tests/") or not path.endswith(".py"):
                raise ValueError("source-test evidence keys must be Python test paths")
        return values


class _TestObservationDocument(TypedDict):
    outcome: _Outcome
    observed_sources: list[str]


class _EvidenceDocument(TypedDict):
    schema: Literal["alphus.source-test-coverage"]
    schema_version: Literal[1]
    revision: str
    complete: bool
    tests: dict[str, _TestObservationDocument]


def _read_policy(root: Path) -> _CoveragePolicy:
    config_path = repo_path(root, "quality-gates.toml")
    document = _QualityGateConfig.model_validate(
        tomllib.loads(config_path.read_text(encoding="utf-8"))
    )
    policy = document.checks.source_test_coverage
    repo_path(root, policy.evidence_file)
    if not repo_path_is_within(policy.evidence_file, "build"):
        raise ValueError("source-test evidence must be written under build/")

    for relationship in policy.relationships:
        source_path = repo_path(root, relationship.source)
        if not source_path.is_file():
            raise ValueError(f"source-test source does not exist: {relationship.source}")
        for test in relationship.tests:
            test_path = repo_path(root, test)
            if not test.startswith("tests/") or not test.endswith(".py") or not test_path.is_file():
                raise ValueError(f"source-test test must be an existing tests/*.py file: {test}")
    return policy


def source_test_coverage_modules(root: Path) -> tuple[str, ...]:
    """Return importable module names for the explicitly mapped Python sources."""
    policy = _read_policy(root.resolve(strict=True))
    modules: set[str] = set()
    for relationship in policy.relationships:
        source = PurePosixPath(relationship.source)
        if source.suffix != ".py" or source.stem == "__init__":
            raise ValueError(
                "source-test coverage instrumentation requires ordinary Python modules: "
                f"{relationship.source}"
            )
        modules.add(".".join(source.with_suffix("").parts))
    return tuple(sorted(modules))


def _contained_artifact_path(root: Path, path: Path, label: str) -> Path:
    candidate = path if path.is_absolute() else root / path
    if candidate.is_symlink():
        raise ValueError(f"{label} must not be a symbolic link")
    resolved_root = root.resolve(strict=True)
    resolved = candidate.resolve(strict=True)
    try:
        resolved.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError(f"{label} must be inside the repository") from error
    if not resolved.is_file():
        raise ValueError(f"{label} must be a regular file")
    return resolved


def _junit_path(root: Path, path: Path) -> Path:
    return _contained_artifact_path(root, path, "pytest JUnit report")


def _coverage_test_path(root: Path, context: str) -> str | None:
    node_id, separator, phase = context.rpartition("|")
    if not separator or phase != "run":
        return None
    test_node, _, _ = node_id.partition("::")
    candidate = Path(test_node)
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return None
    return PurePosixPath(test_node.replace("\\", "/")).as_posix()


def _observed_sources_by_test(
    root: Path, coverage_report: Path, policy: _CoveragePolicy
) -> dict[str, set[str]]:
    report_path = _contained_artifact_path(root, coverage_report, "pytest coverage data file")
    data = CoverageData(basename=str(report_path), read_only=True)
    try:
        data.read()
    except (CoverageException, OSError) as error:
        raise ValueError("pytest coverage data file is unreadable") from error

    sources_by_test: dict[str, set[str]] = {}
    for relationship in policy.relationships:
        for test in relationship.tests:
            sources_by_test.setdefault(test, set()).add(relationship.source)

    measured_paths: dict[Path, str] = {}
    for measured_file in data.measured_files():
        candidate = Path(measured_file)
        if not candidate.is_absolute():
            candidate = root / candidate
        try:
            measured_paths[candidate.resolve(strict=True)] = measured_file
        except (OSError, RuntimeError):
            continue

    observed_by_test: dict[str, set[str]] = {test: set() for test in sources_by_test}
    for test_path, source_set in sources_by_test.items():
        for source in source_set:
            source_path = repo_path(root, source).resolve(strict=True)
            measured_file = measured_paths.get(source_path)
            if measured_file is None:
                continue
            contexts_by_line = data.contexts_by_lineno(measured_file)
            for contexts in contexts_by_line.values():
                for context in contexts:
                    observed_test = _coverage_test_path(root, context)
                    if observed_test == test_path:
                        observed_by_test[test_path].add(source)
                        break
    return observed_by_test


def _test_case_outcome(test_case: ElementTree.Element) -> _Outcome:
    if test_case.find("failure") is not None or test_case.find("error") is not None:
        return "failed"
    if test_case.find("skipped") is not None:
        return "skipped"
    return "passed"


def _case_matches_test(test_case: ElementTree.Element, test_path: str, root: Path) -> bool:
    case_file = test_case.get("file")
    if case_file is None:
        return False
    candidate = Path(case_file)
    if candidate.is_absolute():
        try:
            case_file = candidate.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return False
    else:
        case_file = PurePosixPath(case_file.replace("\\", "/")).as_posix()
    return case_file == test_path


def _evidence(
    root: Path,
    junit_report: Path,
    coverage_report: Path,
    policy: _CoveragePolicy,
) -> SourceTestCoverageEvidence:
    report_path = _junit_path(root, junit_report)
    report = ElementTree.parse(report_path).getroot()
    if report.tag not in {"testsuite", "testsuites"}:
        raise ValueError("pytest JUnit report must have a testsuite root")
    cases = tuple(report.iter("testcase"))

    sources_by_test: dict[str, set[str]] = {}
    for relationship in policy.relationships:
        for test in relationship.tests:
            sources_by_test.setdefault(test, set()).add(relationship.source)
    observed_by_test = _observed_sources_by_test(root, coverage_report, policy)

    observations: list[SourceTestObservation] = []
    complete = True
    for test_path, source_set in sorted(sources_by_test.items()):
        matched = tuple(case for case in cases if _case_matches_test(case, test_path, root))
        outcomes = tuple(_test_case_outcome(case) for case in matched)
        if not outcomes:
            complete = False
            outcome: _Outcome = "not_selected"
            observed_sources: tuple[str, ...] = ()
        elif "failed" in outcomes:
            outcome = "failed"
            observed_sources = tuple(sorted(observed_by_test[test_path] & source_set))
        elif "passed" in outcomes:
            outcome = "passed"
            observed_sources = tuple(sorted(observed_by_test[test_path] & source_set))
        else:
            outcome = "skipped"
            observed_sources = ()
        observations.append(
            SourceTestObservation(
                test_path=test_path,
                outcome=outcome,
                observed_sources=observed_sources,
            )
        )

    revision = git_output(root, "rev-parse", "HEAD")
    return SourceTestCoverageEvidence(
        revision=revision,
        complete=complete,
        tests=tuple(observations),
    )


def write_source_test_coverage_evidence(
    root: Path, junit_report: Path, coverage_report: Path
) -> tuple[SourceTestCoverageEvidence, Path]:
    """Write one ignored build receipt using only configured test relationships."""
    checkout = root.resolve(strict=True)
    policy = _read_policy(checkout)
    evidence = _evidence(checkout, junit_report, coverage_report, policy)
    destination = repo_path(checkout, policy.evidence_file)
    destination.parent.mkdir(parents=True, exist_ok=True)
    document: _EvidenceDocument = {
        "schema": "alphus.source-test-coverage",
        "schema_version": 1,
        "revision": evidence.revision,
        "complete": evidence.complete,
        "tests": {
            item.test_path: {
                "outcome": item.outcome,
                "observed_sources": list(item.observed_sources),
            }
            for item in evidence.tests
        },
    }
    serialized = json.dumps(document, indent=2, sort_keys=True) + "\n"
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary_path = Path(stream.name)
            stream.write(serialized)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
    return evidence, destination


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--junitxml", type=Path, required=True)
    parser.add_argument("--coverage-data-file", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        evidence, destination = write_source_test_coverage_evidence(
            args.root.resolve(), args.junitxml, args.coverage_data_file
        )
    except (OSError, ValueError, CoverageException, ElementTree.ParseError) as error:
        parser.error(str(error))
    checked = sum(item.outcome in {"passed", "failed"} for item in evidence.tests)
    print(
        f"Wrote {destination.relative_to(args.root.resolve()).as_posix()}: "
        f"{checked} selected, {len(evidence.tests) - checked} unselected, "
        f"revision {evidence.revision}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
