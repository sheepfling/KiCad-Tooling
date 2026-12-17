"""Project-authored hole-to-hole minimum review regressions."""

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
from kicad_tooling.hwrepo.pcb_drc_project_settings import (
    configured_minimum_hole_to_hole_clearance_nm,
)
from kicad_tooling.hwrepo.pcb_hole_to_hole_clearance_minimum_models import (
    PcbHoleToHoleClearanceMinimumMap,
)
from kicad_tooling.hwrepo.pcb_hole_to_hole_clearance_minimum_review import (
    RULE_ID,
    hole_to_hole_clearance_minimum_candidates,
)
from tests.design_lint_fixtures import coach
from tests.pcb_drill_minimum_support import PROJECT_RELATIVE, synthetic_pcb_settings_project

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-hole-to-hole-clearance-minimum"
FIXTURE_SHA256 = {
    "board.kicad_pcb": "b70dac3959f22c7fabda70249bafa755bc7328798aedbc7f941f9040b1fbf649",
    "boundary.kicad_pro": "b74bd4fba6543275d3746d646c3d8eed4d2960e8e6dd9dd8e74a7a0d703c343e",
    "enforced.kicad_pro": "4864c05fb63f7f8a5ece7c2b279e45ca3fc8a89a663b657079fdacd88cd5012c",
    "not-explicit.kicad_pro": "9dcd9002c17cb78ed447b5f19d9e5f6337fcbbcacd0b9a71a11b31d2d358746a",
    "weaker.kicad_pro": "95b3be8905d1417a1e7eec2a3189d1d33d7aee1dad72e358ff345aea3e880bcd",
}
SETTING_PATH = "board/design_settings/rules/min_hole_to_hole"


def _map(minimum_nm: int = 400_000) -> PcbHoleToHoleClearanceMinimumMap:
    return PcbHoleToHoleClearanceMinimumMap(
        basis="Synthetic reviewed mechanically drilled hole spacing capability",
        minimum_hole_to_hole_clearance_nm=minimum_nm,
    )


def _project(
    tmp_path: Path,
    settings: str = "weaker.kicad_pro",
    *,
    version: str = "10.0.5",
    kind: ProjectKind = ProjectKind.PCB,
) -> tuple[Path, Path, ProjectConfig, Mapping[str, str]]:
    return synthetic_pcb_settings_project(
        tmp_path,
        (FIXTURES / settings).read_text(encoding="utf-8"),
        version=version,
        kind=kind,
    )


def _scan(
    root: Path,
    config: ProjectConfig,
    source_hashes: Mapping[str, str],
    requirement_map: PcbHoleToHoleClearanceMinimumMap | None = None,
):
    policy = DesignLintPolicy(pcb_hole_to_hole_clearance_minimum_map=requirement_map or _map())
    return hole_to_hole_clearance_minimum_candidates(root, config, policy, source_hashes)


def test_hole_clearance_evidence_rejects_changed_projection(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path)
    candidate = _scan(root, config, hashes)[0]
    with pytest.raises(ValueError, match="source-bound projection"):
        replace(candidate, evidence={"source_sha256": ("0" * 64,)})


def test_hole_clearance_evidence_rejects_satisfied_requirement(tmp_path: Path) -> None:
    root, _, config, hashes = _project(tmp_path)
    source = _scan(root, config, hashes)[0].source_evidence
    with pytest.raises(ValueError, match="underconfigured floor"):
        replace(source, requirement=_map(source.configured_nm))


def test_synthetic_fixture_sources_match_reviewed_hashes() -> None:
    actual = {
        name: hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() for name in FIXTURE_SHA256
    }

    assert actual == FIXTURE_SHA256
    readme = (FIXTURES / "README.md").read_text(encoding="utf-8")
    assert all(value in readme for value in FIXTURE_SHA256.values())


def test_underconfigured_minimum_is_bound_to_authored_requirement(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)

    finding = _scan(root, config, source_hashes)[0]

    assert finding.rule_id == RULE_ID
    assert finding.subject == f"{PROJECT_RELATIVE}#{SETTING_PATH}"
    assert "200000 nm" in finding.message
    assert "400000 nm" in finding.message
    assert finding.evidence == {
        "source_path": (PROJECT_RELATIVE,),
        "source_sha256": (digest(project),),
        "kicad_version": ("10.0.5",),
        "setting_path": (SETTING_PATH,),
        "requirement_map_sha256": (digest_bytes(_map().model_dump_json().encode("utf-8")),),
        "requirement_basis": ("Synthetic reviewed mechanically drilled hole spacing capability",),
        "required_minimum_hole_to_hole_clearance_nm": ("400000",),
        "configured_minimum_hole_to_hole_clearance_nm": ("200000",),
    }


@pytest.mark.parametrize(
    ("settings", "minimum_nm"),
    (("boundary.kicad_pro", 300_000), ("enforced.kicad_pro", 400_000)),
)
def test_matching_or_stricter_minimum_is_quiet(
    tmp_path: Path, settings: str, minimum_nm: int
) -> None:
    root, _, config, source_hashes = _project(tmp_path, settings)

    assert _scan(root, config, source_hashes, _map(minimum_nm)) == ()


def test_missing_setting_is_reviewed_without_assuming_default(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path, "not-explicit.kicad_pro")

    finding = _scan(root, config, source_hashes)[0]

    assert finding.evidence["configured_minimum_hole_to_hole_clearance_nm"] == ("NOT_EXPLICIT",)
    assert "effective default is not assumed" in finding.message


def test_missing_requirement_is_not_applicable(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path)

    assert (
        hole_to_hole_clearance_minimum_candidates(root, config, DesignLintPolicy(), source_hashes)
        == ()
    )


def test_setting_parser_uses_integer_nanometers_and_rejects_invalid_values() -> None:
    assert (
        configured_minimum_hole_to_hole_clearance_nm(
            '{"board":{"design_settings":{"rules":{"min_hole_to_hole":0.3}}}}'
        )
        == 300_000
    )
    with pytest.raises(ValueError, match="non-negative finite"):
        configured_minimum_hole_to_hole_clearance_nm(
            '{"board":{"design_settings":{"rules":{"min_hole_to_hole":-0.1}}}}'
        )
    with pytest.raises(ValueError, match="integer-nanometer precision"):
        configured_minimum_hole_to_hole_clearance_nm(
            '{"board":{"design_settings":{"rules":{"min_hole_to_hole":0.0000001}}}}'
        )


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
    root, _, config, source_hashes = _project(tmp_path)
    candidate = _scan(root, config, source_hashes)[0]
    policy = DesignLintPolicy(
        rules=()
        if override is None
        else (DesignLintRuleOverride(rule_id=RULE_ID, mode=override, reason="Synthetic test"),)
    )

    report = evaluate(
        "synthetic-hole-to-hole-clearance-minimum",
        coach(NetlistContract(components={}, nets={})),
        policy,
        pcb_native_drc_candidates=(candidate,),
    )

    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert finding.mode == expected_mode
    assert finding.disposition == expected_disposition


def test_exact_fingerprint_ignore_is_supported(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path)
    candidate = _scan(root, config, source_hashes)[0]
    baseline = evaluate(
        "synthetic-hole-to-hole-clearance-minimum",
        coach(NetlistContract(components={}, nets={})),
        DesignLintPolicy(),
        pcb_native_drc_candidates=(candidate,),
    )
    fingerprint = next(item.fingerprint for item in baseline.findings if item.rule_id == RULE_ID)
    report = evaluate(
        "synthetic-hole-to-hole-clearance-minimum",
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


@pytest.mark.parametrize("version", ("9.0.7", "10.0.6", "11.0.0"))
def test_unreviewed_native_versions_are_rejected(tmp_path: Path, version: str) -> None:
    root, _, config, source_hashes = _project(tmp_path, version=version)

    with pytest.raises(ValueError, match="do not support KiCad"):
        _scan(root, config, source_hashes)


def test_non_pcb_project_is_out_of_scope(tmp_path: Path) -> None:
    root, _, config, source_hashes = _project(tmp_path, kind=ProjectKind.SCHEMATIC)

    assert _scan(root, config, source_hashes) == ()


def test_stale_project_settings_are_rejected(tmp_path: Path) -> None:
    root, project, config, source_hashes = _project(tmp_path)
    project.write_text('{"board":{"design_settings":{"rules":{"min_hole_to_hole":0.4}}}}')

    with pytest.raises(ValueError, match="differ from source-bound"):
        _scan(root, config, source_hashes)


def test_json_key_order_preserves_review_semantics(tmp_path: Path) -> None:
    first_root, _, first_config, first_hashes = _project(tmp_path / "first")
    second_root, _, second_config, second_hashes = _project(tmp_path / "second")
    second_file = second_root / PROJECT_RELATIVE
    second_file.write_text(
        '{"board":{"design_settings":{"rules":{"min_hole_to_hole":0.2},"meta":{"version":3}}}}',
        encoding="utf-8",
    )
    second_hashes = {PROJECT_RELATIVE: digest(second_file)}

    first = _scan(first_root, first_config, first_hashes)[0]
    second = _scan(second_root, second_config, second_hashes)[0]

    assert first.message == second.message
    assert first.subject == second.subject
    assert (
        first.evidence["configured_minimum_hole_to_hole_clearance_nm"]
        == (second.evidence["configured_minimum_hole_to_hole_clearance_nm"])
    )
