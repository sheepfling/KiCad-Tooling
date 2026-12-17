"""Project-authored solder-mask web minimum review regressions."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest, digest_bytes
from kicad_tooling.hwrepo.models import NetlistContract, ProjectConfig, ProjectKind
from kicad_tooling.hwrepo.pcb_drc_board_settings import configured_minimum_solder_mask_sliver_nm
from kicad_tooling.hwrepo.pcb_solder_mask_web_minimum_models import PcbSolderMaskWebMinimumMap
from kicad_tooling.hwrepo.pcb_solder_mask_web_minimum_review import (
    RULE_ID,
    solder_mask_web_minimum_candidates,
)
from tests.design_lint_fixtures import coach
from tests.pcb_board_settings_support import (
    BOARD_RELATIVE,
    PROJECT_RELATIVE,
    synthetic_pcb_board_settings_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-solder-mask-web-minimum"
FIXTURE_SHA256 = {
    "board.kicad_pro": "fb2e7c4d3f563394a0bb588ff34e44f226de440922290ff0b919770b9381828d",
    "boundary.kicad_pcb": "1c09d11d426f039cf509abff13bae71118ce28de17313d05ab29b5d282933866",
    "default.kicad_pcb": "8ba5afc40c761f012088fa32183c27193bacf89227fc43586d95e5ab6c3c407b",
    "fault.kicad_pcb": "a3534b1a15ee9be9feb86d78e0f28a0aa8321c766541e52bf906159f423ec90c",
    "underconfigured.kicad_pcb": "3cc16f00dc04d86a364d65f643b05ac5a6532f3b9eb51ff125214daa0d293393",
}


def _map(minimum_nm: int = 400_000) -> PcbSolderMaskWebMinimumMap:
    return PcbSolderMaskWebMinimumMap(
        basis="Synthetic reviewed fabricator solder-mask web capability",
        minimum_solder_mask_web_width_nm=minimum_nm,
    )


def _project(
    tmp_path: Path,
    board_name: str = "underconfigured.kicad_pcb",
    *,
    version: str = "10.0.5",
    kind: ProjectKind = ProjectKind.PCB,
    project_source: str = '{"board":{"design_settings":{"rules":{}}}}\n',
):
    return synthetic_pcb_board_settings_project(
        tmp_path,
        (FIXTURES / board_name).read_text(encoding="utf-8"),
        version=version,
        kind=kind,
        project_source=project_source,
    )


def _scan(
    root: Path,
    config: ProjectConfig,
    source_hashes: Mapping[str, str],
    requirement_map: PcbSolderMaskWebMinimumMap | None = None,
):
    policy = DesignLintPolicy(pcb_solder_mask_web_minimum_map=requirement_map or _map())
    return solder_mask_web_minimum_candidates(root, config, policy, source_hashes)


def test_synthetic_fixture_sources_match_reviewed_hashes() -> None:
    actual = {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in FIXTURE_SHA256
    }

    assert actual == FIXTURE_SHA256
    readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
    assert all(value in readme for value in FIXTURE_SHA256.values())


def test_solder_mask_evidence_rejects_changed_projection(tmp_path: Path) -> None:
    root, _, _, config, hashes = _project(tmp_path)
    candidate = _scan(root, config, hashes)[0]
    with pytest.raises(ValueError, match="source-bound projection"):
        replace(candidate, evidence={"source_sha256": ("0" * 64,)})


def test_solder_mask_evidence_rejects_satisfied_requirement(tmp_path: Path) -> None:
    root, _, _, config, hashes = _project(tmp_path)
    source = _scan(root, config, hashes)[0].source_evidence
    with pytest.raises(ValueError, match="underconfigured floor"):
        replace(source, requirement=_map(source.effective_nm))


def test_underconfigured_solder_mask_web_is_bound_to_board_source(tmp_path: Path) -> None:
    root, _project_path, board, config, source_hashes = _project(tmp_path)

    candidates = _scan(root, config, source_hashes)

    assert len(candidates) == 1
    finding = candidates[0]
    assert finding.rule_id == RULE_ID
    assert finding.subject == f"{BOARD_RELATIVE}#setup/solder_mask_min_width"
    assert "200000 nm" in finding.message
    assert "400000 nm" in finding.message
    assert finding.evidence == {
        "source_path": (BOARD_RELATIVE,),
        "source_sha256": (digest(board),),
        "kicad_version": ("10.0.5",),
        "setting_path": ("setup/solder_mask_min_width",),
        "requirement_map_sha256": (digest_bytes(_map().model_dump_json().encode("utf-8")),),
        "requirement_basis": ("Synthetic reviewed fabricator solder-mask web capability",),
        "required_minimum_solder_mask_web_width_nm": ("400000",),
        "configured_minimum_solder_mask_sliver_nm": ("200000",),
        "effective_minimum_solder_mask_sliver_nm": ("200000",),
    }


@pytest.mark.parametrize(
    ("board_name", "minimum_nm"),
    (("boundary.kicad_pcb", 300_000), ("fault.kicad_pcb", 400_000)),
)
def test_matching_or_stricter_solder_mask_floor_is_quiet(
    tmp_path: Path, board_name: str, minimum_nm: int
) -> None:
    root, _project_path, _board, config, source_hashes = _project(tmp_path, board_name)

    assert _scan(root, config, source_hashes, _map(minimum_nm)) == ()


def test_absent_board_setting_uses_audited_zero_default(tmp_path: Path) -> None:
    root, _project_path, _board, config, source_hashes = _project(tmp_path, "default.kicad_pcb")

    finding = _scan(root, config, source_hashes)[0]

    assert finding.evidence["configured_minimum_solder_mask_sliver_nm"] == ("NOT_EXPLICIT",)
    assert finding.evidence["effective_minimum_solder_mask_sliver_nm"] == ("0",)


def test_project_json_does_not_replace_board_file_setting(tmp_path: Path) -> None:
    legacy_project_value = '{"board":{"design_settings":{"rules":{"solder_mask_min_width":0.4}}}}\n'
    root, _project_path, _board, config, source_hashes = _project(
        tmp_path,
        "underconfigured.kicad_pcb",
        project_source=legacy_project_value,
    )

    finding = _scan(root, config, source_hashes)[0]

    assert finding.evidence["configured_minimum_solder_mask_sliver_nm"] == ("200000",)
    assert finding.evidence["source_path"] == (BOARD_RELATIVE,)


def test_missing_requirement_is_not_applicable(tmp_path: Path) -> None:
    root, _project_path, _board, config, source_hashes = _project(tmp_path)

    assert solder_mask_web_minimum_candidates(root, config, DesignLintPolicy(), source_hashes) == ()


@pytest.mark.parametrize(
    ("source", "error"),
    (
        ("(kicad_pcb (setup (solder_mask_min_width)))", "one solder_mask_min_width value"),
        ('(kicad_pcb (setup (solder_mask_min_width "0.2")))', "unquoted solder_mask_min_width"),
        ("(kicad_pcb (setup (solder_mask_min_width 0.2 (extra 1))))", "leaf solder_mask_min_width"),
        ("(kicad_pcb (setup (solder_mask_min_width -0.1)))", "non-negative finite"),
        ("(kicad_pcb (setup (solder_mask_min_width 0.0000001)))", "integer-nanometer precision"),
        ("(kicad_pcb (setup (solder_mask_min_width nan)))", "non-negative finite"),
        (
            "(kicad_pcb (setup (solder_mask_min_width 0.2) (solder_mask_min_width 0.3)))",
            "Expected one solder_mask_min_width node",
        ),
    ),
)
def test_board_setting_parser_rejects_invalid_or_ambiguous_values(source: str, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        configured_minimum_solder_mask_sliver_nm(source)


@pytest.mark.parametrize("version", ("9.0.7", "10.0.6", "11.0.0"))
def test_unreviewed_native_versions_are_rejected(tmp_path: Path, version: str) -> None:
    root, _project_path, _board, config, source_hashes = _project(tmp_path, version=version)

    with pytest.raises(ValueError, match="do not support KiCad"):
        _scan(root, config, source_hashes)


def test_non_pcb_project_is_out_of_scope(tmp_path: Path) -> None:
    root, _project_path, _board, config, source_hashes = _project(
        tmp_path, kind=ProjectKind.SCHEMATIC
    )

    assert _scan(root, config, source_hashes) == ()


def test_unhashed_or_stale_board_source_is_rejected(tmp_path: Path) -> None:
    root, _project_path, board, config, source_hashes = _project(tmp_path)
    with pytest.raises(ValueError, match="outside source-bound"):
        _scan(root, config, {PROJECT_RELATIVE: source_hashes[PROJECT_RELATIVE]})

    board.write_text(board.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="differ from source-bound"):
        _scan(root, config, source_hashes)


@pytest.mark.parametrize(
    ("override", "expected_mode", "expected_disposition"),
    ((None, "review", "OPEN"), ("block", "block", "OPEN"), ("off", "off", "RULE_OFF")),
)
def test_project_policy_controls_review_block_and_off_modes(
    tmp_path: Path,
    override: str | None,
    expected_mode: str,
    expected_disposition: str,
) -> None:
    root, _project_path, _board, config, source_hashes = _project(tmp_path)
    candidate = _scan(root, config, source_hashes)[0]
    policy = DesignLintPolicy(
        rules=()
        if override is None
        else (DesignLintRuleOverride(rule_id=RULE_ID, mode=override, reason="Synthetic test"),)
    )
    report = evaluate(
        "synthetic-solder-mask-web-minimum",
        coach(NetlistContract(components={}, nets={})),
        policy,
        pcb_native_drc_candidates=(candidate,),
    )

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.mode == expected_mode
    assert finding.disposition == expected_disposition


def test_exact_fingerprint_ignore_is_supported(tmp_path: Path) -> None:
    root, _project_path, _board, config, source_hashes = _project(tmp_path)
    candidate = _scan(root, config, source_hashes)[0]
    baseline = evaluate(
        "synthetic-solder-mask-web-minimum",
        coach(NetlistContract(components={}, nets={})),
        DesignLintPolicy(),
        pcb_native_drc_candidates=(candidate,),
    )
    fingerprint = next(item.fingerprint for item in baseline.findings if item.rule_id == RULE_ID)
    report = evaluate(
        "synthetic-solder-mask-web-minimum",
        coach(NetlistContract(components={}, nets={})),
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=RULE_ID,
                    fingerprint=fingerprint,
                    reason="Synthetic project-approved exception",
                ),
            )
        ),
        pcb_native_drc_candidates=(candidate,),
    )

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.disposition == "IGNORED"
    assert finding.reason == "Synthetic project-approved exception"


def test_repeated_scan_is_deterministic_for_identical_hashed_sources(tmp_path: Path) -> None:
    root, _project_path, _board, config, source_hashes = _project(tmp_path)

    assert _scan(root, config, source_hashes) == _scan(root, config, source_hashes)
