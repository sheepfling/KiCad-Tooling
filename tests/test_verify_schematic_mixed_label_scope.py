"""Exercise source-bound mixed-label review through project gates."""

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    ProjectTestContract,
    ValidationSummary,
)
from kicad_tooling.validate import hashes
from tests.synthetic_design_lint_project import synthetic_design_lint_project

RULE_ID = "schematic.mixed_label_scope"
FIXTURES = Path(__file__).parent / "fixtures/design_lint/schematic-global-local-name"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.template_checkout,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def _project(base: Path, case: str, mode: str | None) -> tuple[Path, Path]:
    policy = DesignLintPolicy(
        rules=()
        if mode is None
        else (DesignLintRuleOverride(rule_id=RULE_ID, mode=mode, reason="Synthetic"),)
    )
    root, summary_path = synthetic_design_lint_project(base, policy)
    schematic = root / "projects/controller/kicad/controller.kicad_sch"
    schematic.write_bytes((FIXTURES / f"{case}.kicad_sch").read_bytes())
    summary = read_model(summary_path, ValidationSummary)
    source_hashes = hashes(root, ("projects/controller/kicad",))
    checks = dict(summary.checks)
    for name in ("source_scope", "source_unchanged"):
        checks[name] = checks[name].model_copy(update={"source_hashes": source_hashes})
    write_model(summary_path, summary.model_copy(update={"checks": checks}))
    return root, summary_path


@pytest.mark.parametrize(
    "case,mode,expected",
    (
        ("fault", None, "absent"),
        ("fault", "review", "OPEN"),
        ("fault", "block", "OPEN"),
        ("fault", "off", "absent"),
        ("control", "review", "absent"),
    ),
)
def test_mixed_label_project_policy(tmp_path: Path, case: str, mode, expected: str) -> None:
    root, summary = _project(tmp_path, case, mode)
    from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary

    report = inspect_design_lint_summary(root, "controller", summary)
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    if expected == "absent":
        assert not findings
    else:
        (finding,) = findings
        assert finding.disposition == expected
        assert finding.mode == mode
        assert finding.evidence["label"] == ("DATA",)
        assert finding.evidence["schematic_sha256"] == (
            sha256((FIXTURES / "fault.kicad_sch").read_bytes()).hexdigest(),
        )
        if mode == "block":
            assert report.status in {"FAIL", "BLOCKED"}
            assert finding.mode == "block"


def test_mixed_label_ignore_is_bound_to_source(tmp_path: Path) -> None:
    root, summary = _project(tmp_path, "fault", "review")
    from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary

    baseline = inspect_design_lint_summary(root, "controller", summary)
    (finding,) = (item for item in baseline.findings if item.rule_id == RULE_ID)
    contract_path = root / "projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint
    assert policy is not None
    write_model(
        contract_path,
        contract.model_copy(
            update={
                "design_lint": policy.model_copy(
                    update={
                        "ignores": (
                            DesignLintIgnore(
                                rule_id=RULE_ID, fingerprint=finding.fingerprint, reason="Reviewed"
                            ),
                        )
                    }
                )
            }
        ),
    )
    ignored = inspect_design_lint_summary(root, "controller", summary)
    assert (
        next(item for item in ignored.findings if item.rule_id == RULE_ID).disposition == "IGNORED"
    )
