"""Guard the repository policy report's retained issue/status contract."""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Literal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo import models, repository_policy_models

pytestmark = pytest.mark.architecture

_ROOT = Path(__file__).parents[1]


def test_repository_policy_owner_stays_small_and_declares_its_status_dependency() -> None:
    owner = _ROOT / "kicad_tooling/hwrepo/repository_policy_models.py"
    imports = {
        node.module
        for node in ast.walk(ast.parse(owner.read_text(encoding="utf-8")))
        if isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module != "__future__"
    }

    assert len(owner.read_text(encoding="utf-8").splitlines()) < 500
    assert imports == {"typing", "pydantic", "model_primitives", "report_status"}


@pytest.mark.parametrize(
    ("status", "issues"),
    (("PASS", ()), ("FAIL", ("unregistered project",))),
)
def test_repository_policy_report_round_trips_matching_status(
    status: Literal["PASS", "FAIL"], issues: tuple[str, ...]
) -> None:
    report = repository_policy_models.RepositoryPolicyReport(status=status, issues=issues)

    assert models.RepositoryPolicyReport is repository_policy_models.RepositoryPolicyReport
    assert (
        repository_policy_models.RepositoryPolicyReport.model_validate_json(
            report.model_dump_json()
        )
        == report
    )


@pytest.mark.parametrize(
    ("status", "issues"),
    (("PASS", ("unregistered project",)), ("FAIL", ())),
)
def test_repository_policy_report_rejects_status_that_disagrees_with_issues(
    status: Literal["PASS", "FAIL"], issues: tuple[str, ...]
) -> None:
    with pytest.raises(ValidationError, match="status must match whether issues were recorded"):
        repository_policy_models.RepositoryPolicyReport(status=status, issues=issues)
