"""Review source-bound zone priorities and native defaults."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_zone_priority_models import (
    PcbZonePriorityMap,
    PcbZonePriorityRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_priority_review import zone_priority_candidates
from kicad_tooling.hwrepo.pcb_zone_priority_source import configured_zone_priorities
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-priority"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_priority_mismatch"),
]


def _policy():
    return DesignLintPolicy(
        pcb_zone_priority_map=PcbZonePriorityMap(
            requirements=(
                PcbZonePriorityRequirement(zone_uuid=UUID, priority=2, basis="Synthetic"),
            )
        )
    )


@pytest.mark.parametrize(("name", "found"), (("low", True), ("expected", False)))
def test_zone_priority_boundary(tmp_path, name, found):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / f"{name}.kicad_pcb").read_text()
    )
    assert bool(zone_priority_candidates(root, config, _policy(), hashes)) is found


def test_missing_and_stale_priority(tmp_path):
    text = (FIXTURES / "low.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    assert configured_zone_priorities(text.replace("(priority 1)", ""))[UUID] == 0
    board.write_text(text.replace("(priority 1)", "(priority 3)"))
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_priority_candidates(root, config, _policy(), hashes)


def test_authored_priority_rejects_unsupported_version(tmp_path):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / "low.kicad_pcb").read_text()
    )
    unsupported = type(config)(**{**vars(config), "kicad_version": "10.0.99"})
    with pytest.raises(ValueError, match="do not support KiCad 10.0.99"):
        zone_priority_candidates(root, unsupported, _policy(), hashes)
    assert not zone_priority_candidates(root, unsupported, DesignLintPolicy(), hashes)
