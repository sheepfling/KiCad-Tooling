"""Guard ownership and review limits for the PCB via body heuristic."""

from __future__ import annotations

from pathlib import Path
from typing import get_args, get_type_hints

import pytest

from kicad_tooling.hwrepo.design_lint import rule_catalog
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_via_under_body_models import (
    PcbFootprintOutlineObservation,
    PcbViaUnderBodyConfig,
)
from tests.lint_architecture_support import HWREPO, IMPLEMENTATION_MAX_LINES, TESTS, line_count

pytestmark = [pytest.mark.architecture, pytest.mark.design_lint, pytest.mark.pcb_lint]

_OWNER = "kicad_tooling/hwrepo/pcb_via_under_body.py#pcb_via_under_body_candidates"


def test_rule_and_implementation_models_have_one_pcb_owner() -> None:
    rule = next(item for item in rule_catalog().rules if item.rule_id == "pcb.via_under_body")
    assert rule.implementation_owner == _OWNER
    assert _OWNER in rule.implementation_refs
    assert rule.theme == "pcb"

    policy_type = get_type_hints(DesignLintPolicy)["pcb_via_under_body"]
    snapshot_type = get_type_hints(PcbConnectivitySnapshot)["footprint_outlines"]
    assert PcbViaUnderBodyConfig in get_args(policy_type)
    assert snapshot_type == tuple[PcbFootprintOutlineObservation, ...]

    owner = HWREPO / "pcb_via_under_body.py"
    scan_owner = HWREPO / "design_lint_pcb_via_under_body_scan.py"
    model_owner = HWREPO / "pcb_via_under_body_models.py"
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(scan_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(model_owner) < IMPLEMENTATION_MAX_LINES
    assert line_count(Path(__file__)) < IMPLEMENTATION_MAX_LINES
    assert line_count(TESTS / "test_pcb_via_under_body.py") < IMPLEMENTATION_MAX_LINES
    assert line_count(TESTS / "test_pcb_via_under_body_native.py") < IMPLEMENTATION_MAX_LINES
