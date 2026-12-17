"""Reachability cases for native rule coverage and paste/mask settings."""

from pathlib import Path
from tempfile import TemporaryDirectory

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_creepage_rule_models import PcbCreepageRuleMap
from kicad_tooling.hwrepo.pcb_creepage_rule_review import creepage_rule_candidates
from kicad_tooling.hwrepo.pcb_mask_expansion_models import PcbMaskExpansionMap
from kicad_tooling.hwrepo.pcb_mask_expansion_review import mask_expansion_candidates
from kicad_tooling.hwrepo.pcb_paste_aperture_models import (
    PcbPasteApertureMap,
    PcbPasteApertureRequirement,
)
from kicad_tooling.hwrepo.pcb_paste_aperture_review import paste_aperture_candidates
from kicad_tooling.hwrepo.pcb_paste_margin_models import PcbPasteMarginMap
from kicad_tooling.hwrepo.pcb_paste_margin_review import paste_margin_candidates
from kicad_tooling.hwrepo.pcb_paste_ratio_models import PcbPasteRatioMap
from kicad_tooling.hwrepo.pcb_paste_ratio_review import paste_ratio_candidates
from kicad_tooling.hwrepo.pcb_physical_clearance_rule_models import PcbPhysicalClearanceRuleMap
from kicad_tooling.hwrepo.pcb_physical_clearance_rule_review import (
    physical_clearance_rule_candidates,
)
from kicad_tooling.hwrepo.pcb_physical_hole_rule_models import PcbPhysicalHoleClearanceRuleMap
from kicad_tooling.hwrepo.pcb_physical_hole_rule_review import (
    physical_hole_clearance_rule_candidates,
)
from tests.design_lint_fixtures.pcb_signal_path_source import source_bound_fixture
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures/design_lint"


def additional_pcb_settings_rule_ids() -> set[str]:
    """Run each configured detector against its own synthetic fault source."""
    result: set[str] = set()
    with TemporaryDirectory(prefix="lint-catalog-extra-pcb-") as temporary:
        root = Path(temporary)
        for name, policy, scan in (
            (
                "mask-expansion",
                DesignLintPolicy(
                    pcb_mask_expansion_map=PcbMaskExpansionMap(
                        basis="Synthetic", minimum_expansion_nm=0, maximum_expansion_nm=50_000
                    )
                ),
                mask_expansion_candidates,
            ),
            (
                "paste-margin",
                DesignLintPolicy(
                    pcb_paste_margin_map=PcbPasteMarginMap(
                        basis="Synthetic", minimum_margin_nm=-50_000, maximum_margin_nm=0
                    )
                ),
                paste_margin_candidates,
            ),
            (
                "paste-ratio",
                DesignLintPolicy(
                    pcb_paste_ratio_map=PcbPasteRatioMap(
                        basis="Synthetic", minimum_ratio_ppm=-50_000, maximum_ratio_ppm=0
                    )
                ),
                paste_ratio_candidates,
            ),
            (
                "paste-aperture",
                DesignLintPolicy(
                    pcb_paste_aperture_map=PcbPasteApertureMap(
                        basis="Synthetic",
                        requirements=(
                            PcbPasteApertureRequirement(
                                pad="J1.1",
                                footprint="Synthetic:TestPad",
                                minimum_x_nm=880_000,
                                maximum_x_nm=880_000,
                                minimum_y_nm=1_780_000,
                                maximum_y_nm=1_780_000,
                            ),
                        ),
                    )
                ),
                paste_aperture_candidates,
            ),
        ):
            filename = (
                "fault"
                if name == "paste-aperture"
                else "negative"
                if name == "paste-margin"
                else "excess"
            )
            project, _, _, config, hashes = synthetic_pcb_board_settings_project(
                root / name,
                (FIXTURES / f"pcb-{name}/{filename}.kicad_pcb").read_text(encoding="utf-8"),
            )
            result.update(item.rule_id for item in scan(project, config, policy, hashes))
        for name, policy, scan in (
            (
                "creepage",
                DesignLintPolicy(
                    pcb_creepage_rule_map=PcbCreepageRuleMap(
                        basis="Synthetic",
                        rule_name="SYNTHETIC_CREEPAGE",
                        minimum_creepage_nm=300_000,
                    )
                ),
                creepage_rule_candidates,
            ),
            (
                "physical-clearance",
                DesignLintPolicy(
                    pcb_physical_clearance_rule_map=PcbPhysicalClearanceRuleMap(
                        basis="Synthetic",
                        rule_name="SYNTHETIC_PHYSICAL_CLEARANCE",
                        minimum_clearance_nm=300_000,
                    )
                ),
                physical_clearance_rule_candidates,
            ),
            (
                "physical-hole",
                DesignLintPolicy(
                    pcb_physical_hole_clearance_rule_map=PcbPhysicalHoleClearanceRuleMap(
                        basis="Synthetic",
                        rule_name="SYNTHETIC_PHYSICAL_HOLE",
                        minimum_clearance_nm=300_000,
                    )
                ),
                physical_hole_clearance_rule_candidates,
            ),
        ):
            case_root = root / name
            config, hashes, native, *_ = source_bound_fixture(case_root)
            project = case_root / config.project
            project.with_suffix(".kicad_dru").write_text("(version 1)\n", encoding="utf-8")
            from kicad_tooling.validate import hashes as source_hashes

            hashes = source_hashes(case_root, config.source_roots)
            from kicad_tooling.hwrepo.contracts import read_model, write_model
            from kicad_tooling.hwrepo.native_project_validation_models import ValidationSummary

            summary = read_model(native / "summary.json", ValidationSummary)
            write_model(
                native / "summary.json",
                summary.model_copy(
                    update={
                        "checks": {
                            **summary.checks,
                            "source_scope": summary.checks["source_scope"].model_copy(
                                update={"source_hashes": hashes}
                            ),
                            "source_unchanged": summary.checks["source_unchanged"].model_copy(
                                update={"source_hashes": hashes}
                            ),
                        }
                    }
                ),
            )
            result.update(item.rule_id for item in scan(case_root, config, policy, hashes, native))
    return result
