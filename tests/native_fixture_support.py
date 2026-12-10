"""Shared assertions for read-only native fixture command receipts."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path, PurePosixPath

from kicad_tooling.ci_hosted_component_lint_models import ComponentLintFixtureCase


def typed_component_fixture_cases(
    fixtures: Mapping[str, str],
    expected_subjects: Mapping[str, str | tuple[str, ...] | None],
) -> tuple[ComponentLintFixtureCase, ...]:
    """Adapt legacy test constants into the typed component-lane request."""
    if not fixtures or set(fixtures) != set(expected_subjects):
        raise ValueError("Test fixture paths and expected subjects must have matching case IDs")
    cases: list[ComponentLintFixtureCase] = []
    for case_id, fixture_path in fixtures.items():
        expected = expected_subjects[case_id]
        subjects = (
            () if expected is None else (expected,) if isinstance(expected, str) else expected
        )
        cases.append(
            ComponentLintFixtureCase(
                case_id=case_id,
                fixture_path=PurePosixPath(fixture_path),
                expected_subjects=subjects,
            )
        )
    return tuple(cases)


def assert_native_fixture_mounts(project_root: Path, command_receipt: str) -> None:
    """Require a fixture-only read mount and a separate writable output mount."""
    receipt = project_root / command_receipt
    assert receipt.is_file()
    command = json.loads(receipt.read_text(encoding="utf-8"))
    mounts = tuple(
        command["argv"][index + 1]
        for index, item in enumerate(command["argv"][:-1])
        if item == "-v"
    )
    assert len(mounts) == 2
    assert sum(item.endswith(":/fixtures:ro") for item in mounts) == 1
    assert sum(item.endswith(":/output:rw") for item in mounts) == 1
