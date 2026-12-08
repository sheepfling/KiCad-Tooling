"""Rule-catalog and module-boundary checks for solder-mask web coverage."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_solder_mask_web_coverage import (
    RULE_ID,
    UNCONFIGURED_RULE_ID,
)
from kicad_tooling.hwrepo.pcb_solder_mask_web_models import PcbSolderMaskWebMap

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
]


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_catalog_names_a_pcb_owned_opt_in_source_rule() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == RULE_ID)

    assert rule.theme == "pcb"
    assert rule.status == "active"
    assert rule.default_mode == "off"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/pcb_solder_mask_web_coverage.py#"
        "solder_mask_web_requirement_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert "fabricator" in " ".join(rule.limitations)
    assert rule.supported_kicad_versions == ("10.0.0", "10.0.5")


@pytest.mark.design_lint_rule(rule_id=UNCONFIGURED_RULE_ID)
def test_catalog_names_a_default_review_source_bound_coverage_prompt() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == UNCONFIGURED_RULE_ID)

    assert rule.theme == "pcb"
    assert rule.status == "active"
    assert rule.default_mode == "review"
    assert rule.implementation_owner == (
        "kicad_tooling/hwrepo/pcb_solder_mask_web_coverage.py#"
        "solder_mask_web_requirement_unconfigured_candidates"
    )
    assert rule.implementation_owner in rule.implementation_refs
    assert rule.supported_kicad_versions == ("10.0.0", "10.0.5")
    assert any("source-hash" in item for item in rule.limitations)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_policy_owns_typed_requirement_from_the_pcb_theme_module() -> None:
    assert PcbSolderMaskWebMap.__module__ == ("kicad_tooling.hwrepo.pcb_solder_mask_web_models")
    assert "pcb_solder_mask_web_map" in DesignLintPolicy.model_fields
    assert PcbSolderMaskWebMap(basis="Synthetic no-minimum decision", minimum_web_um=0)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=UNCONFIGURED_RULE_ID)
def test_rule_owner_stays_under_review_size_limit() -> None:
    path = Path(__file__).parents[1] / "kicad_tooling/hwrepo/pcb_solder_mask_web_coverage.py"

    assert len(path.read_text(encoding="utf-8").splitlines()) < 500


@pytest.mark.design_lint_rule(rule_id=UNCONFIGURED_RULE_ID)
def test_new_regression_and_reachability_suites_stay_under_review_size_limit() -> None:
    root = Path(__file__).parents[1]
    paths = (
        root / "tests/test_pcb_solder_mask_web_unconfigured.py",
        root / "tests/design_lint_fixtures/catalog_reachability_pcb_solder_mask_web.py",
    )

    assert all(len(path.read_text(encoding="utf-8").splitlines()) < 500 for path in paths)
