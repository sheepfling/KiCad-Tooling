"""Exact Docker-backed native DRC controls for solder-mask web coverage."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import repo_path
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.electrical import selected_config
from kicad_tooling.hwrepo.pcb_solder_mask_web_coverage import (
    RULE_ID,
    solder_mask_web_requirement_candidates,
)
from kicad_tooling.hwrepo.pcb_solder_mask_web_models import PcbSolderMaskWebMap
from kicad_tooling.hwrepo.project_source_hashes import hash_project_sources
from tests.native_kicad_support import execute_kicad_cli
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.template_checkout,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_SOLDER_MASK_WEB_FIXTURES") != "1",
        reason="solder-mask web source fixtures require digest-pinned KiCad containers",
    ),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-track-width-islands"
_OPTIONS = PcbSolderMaskWebMap(
    basis="Synthetic project-authored fabrication minimum",
    minimum_web_um=100,
)
_POLICY = DesignLintPolicy(
    pcb_solder_mask_web_map=_OPTIONS,
    rules=(
        DesignLintRuleOverride(
            rule_id=RULE_ID,
            mode="review",
            reason="Exercise authored solder-mask setting coverage",
        ),
    ),
)
_CASES = {"below-requirement": "0.05", "matching-control": "0.1"}


@pytest.mark.parametrize("version", ("10.0.0", "10.0.5"))
def test_native_drc_is_clean_while_authored_setting_mismatch_is_caught(
    tmp_path: Path, version: str
) -> None:
    results = {}
    for case, width_mm in _CASES.items():
        board_source = (FIXTURES / "fault.kicad_pcb").read_text(encoding="utf-8")
        board_source = board_source.replace(
            "(setup (pad_to_mask_clearance 0))",
            f"(setup (pad_to_mask_clearance 0) (solder_mask_min_width {width_mm}))",
            1,
        )
        root, _summary = synthetic_design_lint_project(
            tmp_path / f"{version}-{case}",
            _POLICY,
            kicad_version=version,
            image=PINNED_NATIVE_KICAD_IMAGES[version],
            board_source=board_source,
        )
        config = selected_config(root, "controller")
        assert config.kicad_version == version
        assert config.image == PINNED_NATIVE_KICAD_IMAGES[version]
        board_path = repo_path(root, config.project).with_suffix(".kicad_pcb")
        shutil.copyfile(FIXTURES / "fp-lib-table", board_path.parent / "fp-lib-table")
        shutil.copytree(FIXTURES / "Synthetic.pretty", board_path.parent / "Synthetic.pretty")

        drc_output = root / "build" / f"native-drc-{case}"
        drc_output.mkdir(parents=True)
        drc_json = drc_output / "drc.json"
        drc = execute_kicad_cli(
            config.image,
            (
                "kicad-cli",
                "pcb",
                "drc",
                "--severity-all",
                "--format",
                "json",
                "--output",
                str(drc_json),
                str(board_path),
            ),
            root,
            home_directory=f"solder-mask-web-{version}-{case}",
        )
        assert drc.error is None, drc.model_dump_json(indent=2)
        assert drc.returncode == 0, drc.model_dump_json(indent=2)
        native_report = json.loads(drc_json.read_text(encoding="utf-8"))
        assert native_report["violations"] == [], native_report
        assert native_report["unconnected_items"] == [], native_report

        source_hashes = hash_project_sources(root, config.source_roots)
        results[case] = solder_mask_web_requirement_candidates(
            root,
            config,
            _POLICY,
            source_hashes,
        )

    assert len(results["below-requirement"]) == 1
    assert results["below-requirement"][0].evidence["configured_minimum_web_nm"] == ("50000",)
    assert results["matching-control"] == ()
