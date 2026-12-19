"""Exercise board-only DRC evidence with pinned native KiCad output."""

import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_board_only import inspect_board_only
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.models import (
    CheckEvidence,
    CommandEvidence,
    IgnoredChecks,
    PcbOnlyValidationContract,
    ProjectKind,
    ValidationSummary,
)
from kicad_tooling.hwrepo.pcb_clearance_minimum_models import PcbClearanceMinimumMap
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.design_lint_fixtures.pcb_signal_path_source import source_bound_fixture
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import PINNED_NATIVE_KICAD_IMAGES

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_BOARD_ONLY") != "1",
        reason="Board-only native validation uses pinned KiCad containers",
    ),
]


@pytest.mark.parametrize("version,image", tuple(PINNED_NATIVE_KICAD_IMAGES.items()))
@pytest.mark.parametrize(
    ("settings", "expected"), (("underconfigured", "REVIEW"), ("boundary", "PASS"))
)
def test_board_only_native_drc(
    tmp_path: Path, version: str, image: str, settings: str, expected: str
) -> None:
    config, _, native, *_ = source_bound_fixture(tmp_path)
    fixture = Path(__file__).parent / "fixtures/design_lint/pcb-clearance-minimum"
    project = tmp_path / config.project
    board = project.with_suffix(".kicad_pcb")
    assert digest(fixture / "board.kicad_pcb") == (
        "8ba5afc40c761f012088fa32183c27193bacf89227fc43586d95e5ab6c3c407b"
    )
    assert digest(fixture / "underconfigured.kicad_pro") == (
        "370b099723780a86eaf7046902e1829feb1748b754051c38c77ff180ebd7966b"
    )
    shutil.copyfile(fixture / "board.kicad_pcb", board)
    assert digest(fixture / "boundary.kicad_pro") == (
        "73b8130b5814ae6340aa75f7fea8f84dec91efe11e4a9881e7f4e02ccda68776"
    )
    shutil.copyfile(fixture / f"{settings}.kicad_pro", project)
    project.with_suffix(".kicad_dru").unlink()
    drc = native / "drc.json"
    argv = (
        "kicad-cli",
        "pcb",
        "drc",
        "--format",
        "json",
        "--severity-all",
        "--exit-code-violations",
        "--refill-zones",
        "--output",
        str(drc),
        str(board),
    )
    command = execute_kicad_cli(image, argv, tmp_path, home_directory="board-only-native")
    assert command.error is None and command.returncode in {0, 5}, command.stderr
    payload = json.loads(drc.read_text())
    assert payload["kicad_version"] == version
    ignored = (
        "footprint_filters_mismatch",
        "footprint_type_mismatch",
        "missing_courtyard",
        "track_not_centered_on_via",
        "tuning_profile_track_geometries",
    )
    assert tuple(sorted(row["key"] for row in payload["ignored_checks"])) == ignored
    config = config.model_copy(
        update={
            "kind": ProjectKind.PCB_ONLY,
            "kicad_version": version,
            "image": image,
            "validation": PcbOnlyValidationContract(
                kind=ProjectKind.PCB_ONLY,
                expected_ignored_checks=IgnoredChecks(erc=(), drc=ignored),
            ),
        }
    )
    hashes = hash_project_sources(tmp_path, config.source_roots)
    # Normalize container paths to the host invocation for the receipt adapter.
    write_model(
        native / "drc.command.json",
        CommandEvidence(argv=argv, started_utc="native fixture", returncode=command.returncode),
    )
    count = sum(len(payload[key]) for key in ("violations", "unconnected_items"))
    status = "FAIL" if count or command.returncode else "PASS"
    summary_path = native / "summary.json"
    summary = read_model(summary_path, ValidationSummary)
    write_model(
        summary_path,
        summary.model_copy(
            update={
                "project_kind": ProjectKind.PCB_ONLY,
                "status": status,
                "checks": {
                    "source_scope": CheckEvidence(status="PASS", source_hashes=hashes),
                    "source_unchanged": CheckEvidence(status="PASS", source_hashes=hashes),
                    "toolchain": CheckEvidence(
                        status="PASS", observed_version=version, image=image
                    ),
                    "drc": CheckEvidence(
                        status=status, returncode=command.returncode, findings=count
                    ),
                },
                "artifacts_sha256": {
                    "drc.json": digest(drc),
                    "drc.command.json": digest(native / "drc.command.json"),
                },
            }
        ),
    )
    report = inspect_board_only(
        tmp_path,
        config,
        DesignLintPolicy(
            pcb_clearance_minimum_map=PcbClearanceMinimumMap(
                basis="Synthetic minimum", minimum_clearance_nm=300_000
            )
        ),
        native,
    )
    assert report.status == expected
    assert report.board_only_evidence is not None
    assert report.board_only_evidence.kicad_version == version
    if expected == "REVIEW":
        assert report.findings[0].rule_id == "pcb.clearance_minimum_underconfigured"
    else:
        assert not report.findings
