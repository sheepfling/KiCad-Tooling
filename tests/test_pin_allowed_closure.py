"""Validate allowed net bounds against transitive common-net requirements."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.return_path_lint]


def _rules() -> tuple[PinRelationshipRule, ...]:
    return (
        PinRelationshipRule(
            id="join", basis="Synthetic", topology="common_net", pins=("J1.1", "J2.1")
        ),
        PinRelationshipRule(
            id="first", basis="Synthetic", topology="assigned", pins=("J1.1",), allowed_nets=("A",)
        ),
        PinRelationshipRule(
            id="second", basis="Synthetic", topology="assigned", pins=("J2.1",), allowed_nets=("B",)
        ),
    )


def test_first_allowed_set_constrains_transitive_group() -> None:
    rules = _rules()
    for ordered in (rules, rules[::-1]):
        with pytest.raises(ValidationError, match="conflicting allowed nets"):
            PinConnectivityAnalysis(basis="Synthetic", rules=ordered)


def test_overlapping_allowed_sets_remain_valid() -> None:
    rules = _rules()
    second = rules[2].model_copy(update={"allowed_nets": ("A", "B")})
    assert PinConnectivityAnalysis(basis="Synthetic", rules=(*rules[:2], second))
