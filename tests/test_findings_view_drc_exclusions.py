"""End-to-end saved DRC exclusion review evidence."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.findings_view import build_findings_view
from kicad_tooling.hwrepo.models import ValidationSummary
from tests.findings_view_support import add_native_review, select_schematic_geometry_toolchain
from tests.mcp_parity_support import parity_native_evidence, parity_workspace

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.template_checkout]


@pytest.fixture
def evidence(tmp_path: Path) -> tuple[Path, Path]:
    root, island, _ = parity_workspace(tmp_path)
    select_schematic_geometry_toolchain(island)
    native = parity_native_evidence(root, island)
    add_native_review(root, native)
    return root, native


def test_saved_drc_exclusion_is_shown_as_a_possible_match(
    evidence: tuple[Path, Path],
) -> None:
    import json

    from kicad_tooling.hwrepo.discovery import load_config
    from kicad_tooling.hwrepo.evidence import digest
    from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources

    root, native = evidence
    config = load_config(root, "examples/projects/controller/project.json")
    project = root / config.project
    a = "00000000-0000-0000-0000-000000000001"
    b = "00000000-0000-0000-0000-000000000010"
    marker = f"clearance|-100|200|{a}|{b}"
    settings = json.loads(project.read_text(encoding="utf-8"))
    settings.setdefault("board", {}).setdefault("design_settings", {})["drc_exclusions"] = [
        [marker, "Synthetic review"],
        [f"clearance|-101|200|{a}|{b}", "Other position"],
    ]
    project.write_text(json.dumps(settings), encoding="utf-8")
    drc_path = native.parent / "drc.json"
    drc = json.loads(drc_path.read_text(encoding="utf-8"))
    drc["violations"] = [
        {
            "type": "clearance",
            "severity": "error",
            "description": "Synthetic clearance",
            "excluded": True,
            "comment": "Synthetic review",
            "items": [
                {"description": "A", "uuid": a, "pos": {"x": 10, "y": 10}},
                {"description": "B", "uuid": b, "pos": {"x": 20, "y": 20}},
            ],
        }
    ]
    drc_path.write_text(json.dumps(drc), encoding="utf-8")
    summary = read_model(native, ValidationSummary)
    current = hash_project_sources(root, config.source_roots)
    checks = dict(summary.checks)
    for name in ("source_scope", "source_unchanged"):
        checks[name] = checks[name].model_copy(update={"source_hashes": current})
    checks["drc"] = checks["drc"].model_copy(update={"findings": 3})
    write_model(
        native,
        summary.model_copy(
            update={
                "checks": checks,
                "artifacts_sha256": {**summary.artifacts_sha256, "drc.json": digest(drc_path)},
            }
        ),
    )

    report = build_findings_view(root, "controller", native)
    finding = next(item for item in report.findings if item.rule == "clearance")
    assert finding.evidence["possible_saved_exclusion_markers"] == (
        marker,
        f"clearance|-101|200|{a}|{b}",
    )
    assert finding.evidence["native_exclusion_comment"] == ("Synthetic review",)
