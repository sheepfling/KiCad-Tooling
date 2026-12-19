"""Thermal-via scopes must agree with the board copper stack."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.pcb_copper_stack_models import PcbCopperStackMap
from tests.pcb_thermal_via_support import requirement, thermal_map

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


def test_thermal_scopes_must_agree_on_board_stack() -> None:
    first = requirement()
    second = requirement(
        requirement_id="second",
        reference="U2",
        pad="U2.1",
        copper_stack=("F.Cu", "In1.Cu", "In2.Cu", "B.Cu"),
    )
    with pytest.raises(ValidationError, match="disagree on the board copper stack"):
        DesignLintPolicy(pcb_thermal_via_map=thermal_map(first, second))


def test_thermal_stack_must_match_explicit_board_stack() -> None:
    thermal = thermal_map(requirement())
    matching = PcbCopperStackMap(basis="Synthetic", copper_layers=("F.Cu", "B.Cu"))
    different = PcbCopperStackMap(
        basis="Synthetic", copper_layers=("F.Cu", "In1.Cu", "In2.Cu", "B.Cu")
    )
    assert DesignLintPolicy(pcb_thermal_via_map=thermal, pcb_copper_stack_map=matching)
    with pytest.raises(ValidationError, match="stack declarations disagree"):
        DesignLintPolicy(pcb_thermal_via_map=thermal, pcb_copper_stack_map=different)
