"""Exercise source-marker review policy through project inspection."""

from collections.abc import Callable
from hashlib import sha256
from pathlib import Path
from typing import Literal

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.design_lint_rule_types import DesignLintRuleId
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.validate import hashes
from tests.synthetic_design_lint_project import synthetic_design_lint_project
from tests.test_schematic_duplicate_no_connects import duplicate_no_connect_fixture
from tests.test_schematic_object_identity import identity_fixture
from tests.test_schematic_orphan_junctions import junction_fixture

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.schematic_hierarchy_lint,
    pytest.mark.rule_gate_integrity,
]


@pytest.mark.parametrize(
    ("rule", "fixture"),
    [
        pytest.param(
            "schematic.object_uuid_collision",
            identity_fixture,
            marks=pytest.mark.design_lint_rule(rule_id="schematic.object_uuid_collision"),
        ),
        pytest.param(
            "schematic.duplicate_no_connect",
            duplicate_no_connect_fixture,
            marks=pytest.mark.design_lint_rule(rule_id="schematic.duplicate_no_connect"),
        ),
        pytest.param(
            "schematic.orphan_junction",
            junction_fixture,
            marks=pytest.mark.design_lint_rule(rule_id="schematic.orphan_junction"),
        ),
    ],
)
@pytest.mark.parametrize("mode", ("review", "block", "off"))
def test_marker_policy_and_evidence(
    tmp_path: Path,
    rule: DesignLintRuleId,
    fixture: Callable[[Path], dict[str, str]],
    mode: Literal["review", "block", "off"],
) -> None:
    policy = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=rule, mode=mode, reason="Synthetic review"),)
    )
    root, summary_path = synthetic_design_lint_project(tmp_path, policy)
    directory = root / "projects/controller/kicad"
    fixture(directory)
    source = directory / "root.kicad_sch"
    source.replace(directory / "controller.kicad_sch")
    summary = read_model(summary_path, ValidationSummary)
    source_hashes = hashes(root, ("projects/controller/kicad",))
    checks = dict(summary.checks)
    for name in ("source_scope", "source_unchanged"):
        checks[name] = checks[name].model_copy(update={"source_hashes": source_hashes})
    write_model(summary_path, summary.model_copy(update={"checks": checks}))
    report = inspect_design_lint_summary(root, "controller", summary_path)
    findings = [item for item in report.findings if item.rule_id == rule]
    if mode == "off":
        assert not findings
        return
    (finding,) = findings
    assert finding.mode == mode
    assert finding.disposition == "OPEN"
    assert finding.evidence["schematic_sha256"] == (
        sha256((directory / "controller.kicad_sch").read_bytes()).hexdigest(),
    )
    if mode == "block":
        assert report.status in {"FAIL", "BLOCKED"}

    contract_path = root / "projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    current = contract.design_lint
    assert current is not None
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": current.model_copy(
                    update={
                        "ignores": (
                            DesignLintIgnore(
                                rule_id=rule, fingerprint=finding.fingerprint, reason="Reviewed"
                            ),
                        )
                    }
                )
            }
        ),
    )
    ignored = inspect_design_lint_summary(root, "controller", summary_path)
    assert next(item for item in ignored.findings if item.rule_id == rule).disposition == "IGNORED"
