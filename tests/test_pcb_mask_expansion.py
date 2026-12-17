"""Signed solder-mask expansion and source-binding regressions."""

from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_mask_expansion_models import PcbMaskExpansionMap
from kicad_tooling.hwrepo.pcb_mask_expansion_review import RULE_ID, mask_expansion_candidates
from kicad_tooling.hwrepo.pcb_mask_expansion_source import (
    configured_mask_expansion_nm,
    mask_expansion_overrides,
)
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-mask-expansion"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def policy() -> DesignLintPolicy:
    return DesignLintPolicy(
        pcb_mask_expansion_map=PcbMaskExpansionMap(
            basis="Synthetic reviewed mask expansion",
            minimum_expansion_nm=0,
            maximum_expansion_nm=50_000,
        )
    )


@pytest.mark.parametrize(
    ("name", "found", "value"),
    [
        ("negative", True, "-50000"),
        ("boundary", False, "50000"),
        ("excess", True, "100000"),
        ("absent", False, "0"),
    ],
)
def test_expansion_range_and_source_binding(
    tmp_path: Path, name: str, found: bool, value: str
) -> None:
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text(encoding="utf-8")
    )
    findings = mask_expansion_candidates(root, config, policy(), hashes)
    assert bool(findings) is found
    if findings:
        finding = findings[0]
        assert finding.evidence["effective_expansion_nm"] == (value,)
        assert finding.evidence["source_sha256"] == (digest(board),)
        with pytest.raises(ValueError, match="source-bound projection"):
            replace(finding, evidence={})
    board.write_text("changed", encoding="utf-8")
    with pytest.raises(ValueError, match="differ from source-bound"):
        mask_expansion_candidates(root, config, policy(), hashes)


@pytest.mark.parametrize("value", ["nan", "--1", "0.0000001", '"0.1"', "1 2"])
def test_invalid_expansion_is_rejected(value: str) -> None:
    with pytest.raises(ValueError):
        configured_mask_expansion_nm(f"(kicad_pcb (setup (pad_to_mask_clearance {value})))")


def test_range_and_missing_policy_controls(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        PcbMaskExpansionMap(basis="Synthetic", minimum_expansion_nm=1, maximum_expansion_nm=0)
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, "(kicad_pcb (setup))", version="10.0.6"
    )
    assert mask_expansion_candidates(root, config, DesignLintPolicy(), hashes) == ()
    with pytest.raises(ValueError, match="do not support KiCad"):
        mask_expansion_candidates(root, config, policy(), hashes)


def test_unrelated_fields_preserve_expansion() -> None:
    source = "(kicad_pcb (setup (pad_to_mask_clearance -0.05)))"
    changed = source.replace("(setup", "(general (thickness 2)) (setup")
    assert configured_mask_expansion_nm(source) == configured_mask_expansion_nm(changed) == -50_000


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("overrides", (("J1.1", 0, "pad"), ("J2.1", -20_000, "pad"))),
        ("inherited", (("J1.1", 0, "pad"),)),
    ],
)
def test_effective_override_precedence(
    name: str, expected: tuple[tuple[str, int, str], ...]
) -> None:
    source = (FIXTURES / f"{name}.kicad_pcb").read_text(encoding="utf-8")
    assert mask_expansion_overrides(source) == expected


def test_pad_override_findings_are_scoped_and_bound(tmp_path: Path) -> None:
    source = (FIXTURES / "overrides.kicad_pcb").read_text(encoding="utf-8")
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, source)
    findings = mask_expansion_candidates(root, config, policy(), hashes)
    assert len(findings) == 1
    assert findings[0].evidence["pad_endpoint"] == ("J2.1",)
    assert findings[0].evidence["configured_expansion_nm"] == ("-20000",)
    assert findings[0].evidence["source_sha256"] == (digest(board),)
