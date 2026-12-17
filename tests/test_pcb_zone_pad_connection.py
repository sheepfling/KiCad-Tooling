"""Review explicit per-zone pad connection modes."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_finding_models import DesignLintIgnore, DesignLintRuleOverride
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.models import NetlistContract
from kicad_tooling.hwrepo.pcb_zone_pad_connection_models import (
    PcbZonePadConnectionMap,
    PcbZonePadConnectionRequirement,
)
from kicad_tooling.hwrepo.pcb_zone_pad_connection_review import zone_pad_connection_candidates
from kicad_tooling.hwrepo.pcb_zone_pad_connection_source import configured_zone_pad_connections
from tests.design_lint_fixtures import coach
from tests.pcb_board_settings_support import synthetic_pcb_board_settings_project

FIXTURES = Path(__file__).parent / "fixtures/design_lint/pcb-zone-pad-connection"
UUID = "12345678-1234-5678-1234-567812345678"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.zone_pad_connection_mismatch"),
]


def _policy():
    return DesignLintPolicy(
        pcb_zone_pad_connection_map=PcbZonePadConnectionMap(
            requirements=(
                PcbZonePadConnectionRequirement(zone_uuid=UUID, mode="thermal", basis="Synthetic"),
            )
        )
    )


@pytest.mark.parametrize(
    ("name", "mode"),
    (("solid", "solid"), ("thermal", "thermal"), ("none", "none"), ("tht", "tht_thermal")),
)
def test_zone_pad_connection_modes(tmp_path, name, mode):
    text = (FIXTURES / f"{name}.kicad_pcb").read_text()
    assert configured_zone_pad_connections(text)[UUID] == mode
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    candidates = zone_pad_connection_candidates(root, config, _policy(), hashes)
    assert bool(candidates) == (mode != "thermal")


def test_missing_and_stale_zone(tmp_path):
    text = (FIXTURES / "solid.kicad_pcb").read_text()
    root, _, board, config, hashes = synthetic_pcb_board_settings_project(tmp_path, text)
    board.write_text(text.replace("(connect_pads yes (clearance 0.3))", ""))
    assert configured_zone_pad_connections(board.read_text())[UUID] is None
    with pytest.raises(ValueError, match="differ from source-bound"):
        zone_pad_connection_candidates(root, config, _policy(), hashes)


@pytest.mark.parametrize("mode", ("review", "block", "off", "ignore"))
def test_zone_pad_connection_policy_dispositions(tmp_path, mode):
    root, _, _, config, hashes = synthetic_pcb_board_settings_project(
        tmp_path, (FIXTURES / "solid.kicad_pcb").read_text()
    )
    (candidate,) = zone_pad_connection_candidates(root, config, _policy(), hashes)
    netlist = coach(NetlistContract(components={}, nets={}))
    initial = evaluate("synthetic", netlist, _policy(), pcb_native_drc_candidates=(candidate,))
    finding = next(item for item in initial.findings if item.rule_id == candidate.rule_id)
    if mode == "ignore":
        policy = DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=candidate.rule_id,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic exception",
                ),
            )
        )
    else:
        policy = DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=candidate.rule_id, mode=mode, reason="Synthetic policy"
                ),
            )
        )
    report = evaluate("synthetic", netlist, policy, pcb_native_drc_candidates=(candidate,))
    result = next(item for item in report.findings if item.rule_id == candidate.rule_id)
    assert result.disposition == {"off": "RULE_OFF", "ignore": "IGNORED"}.get(mode, "OPEN")
    if mode != "ignore":
        assert result.mode == mode
