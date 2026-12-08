"""Guard the boundary between project requirements and heuristic defaults."""

from __future__ import annotations

from kicad_tooling.hwrepo.design_lint_catalog import rule_catalog


def test_only_project_authored_exact_requirements_default_to_block() -> None:
    catalog = rule_catalog()
    default_block_rules = {
        rule.rule_id: rule for rule in catalog.rules if rule.default_mode == "block"
    }

    assert set(default_block_rules) == {
        "pcb.required_fitted_reference",
        "pcb.required_board_only_reference",
        "pcb.required_board_only_hole_edge_clearance",
        "pcb.required_board_only_hole_copper_clearance",
    }
    assert all(
        "project-authored" in rule.evidence_adapter.casefold()
        for rule in default_block_rules.values()
    )
    fitted_reference = default_block_rules["pcb.required_fitted_reference"]
    board_only_reference = default_block_rules["pcb.required_board_only_reference"]
    assert "project-authored required fitted-reference map" in fitted_reference.predicate
    assert "do not infer requirements" in fitted_reference.predicate.casefold()
    assert "for each explicitly mapped reference" in board_only_reference.predicate.casefold()
    assert "never infer requirements" in board_only_reference.predicate.casefold()
