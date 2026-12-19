"""Exercise hierarchical label review through project policy."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_project_inspection import inspect_design_lint_summary
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
    DesignLintRuleOverride,
    ProjectManifest,
    ValidationSummary,
)
from kicad_tooling.validate import hashes
from tests.synthetic_design_lint_project import synthetic_design_lint_project

RULE = "schematic.conflicting_hierarchical_label_shapes"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.schematic_lint,
    pytest.mark.template_checkout,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


@pytest.mark.parametrize("mode", ["off", "review", "block"])
def test_hierarchical_conflict_project_policy(tmp_path: Path, mode: str) -> None:
    policy = DesignLintPolicy(
        rules=(DesignLintRuleOverride(rule_id=RULE, mode=mode, reason="Synthetic"),)
    )
    root, summary_path = synthetic_design_lint_project(tmp_path, policy)
    directory = root / "projects/controller/kicad"
    from tempfile import TemporaryDirectory

    from tests.test_schematic_hierarchical_conflicts import _conflict

    with TemporaryDirectory() as temporary:
        source_dir = Path(temporary)
        _conflict(source_dir)
        (directory / "controller.kicad_sch").write_bytes(
            (source_dir / "root.kicad_sch").read_bytes()
        )
        (directory / "channel.kicad_sch").write_bytes(
            (source_dir / "channel.kicad_sch").read_bytes()
        )
    manifest_path = directory.parent / "project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "required_inputs": (*manifest.required_inputs, "kicad/channel.kicad_sch"),
            }
        ),
    )
    summary = read_model(summary_path, ValidationSummary)
    checks = dict(summary.checks)
    for name in ("source_scope", "source_unchanged"):
        checks[name] = checks[name].model_copy(
            update={"source_hashes": hashes(root, ("projects/controller/kicad",))}
        )
    write_model(summary_path, summary.model_copy(update={"checks": checks}))
    report = inspect_design_lint_summary(root, "controller", summary_path)
    findings = [item for item in report.findings if item.rule_id == RULE]
    if mode == "off":
        assert not findings
    else:
        (finding,) = findings
        assert finding.mode == mode
        assert finding.evidence["label_shapes"] == ("input", "output")
        if mode == "block":
            assert report.status in {"FAIL", "BLOCKED"}
