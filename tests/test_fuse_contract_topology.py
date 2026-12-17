"""Validate the fuse contract's distinct-net invariant."""

import pytest
from pydantic import ValidationError

from tests.test_fuse_interrupting import fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_rated_fuse_cannot_share_one_net():
    entry = fuse_spec(fuse_rating()).requirements[0]
    data = entry.model_dump()
    assert type(entry).model_validate(data).nets == ("VIN", "FUSED")
    data["nets"] = ("VIN", "VIN")
    with pytest.raises(ValidationError, match="distinct native nets"):
        type(entry).model_validate(data)


def test_unrated_power_component_keeps_existing_same_net_behavior():
    entry = fuse_spec(fuse_rating()).requirements[0]
    data = entry.model_dump()
    data.update({"fuse_interrupting": None, "nets": ("VIN", "VIN")})
    assert type(entry).model_validate(data).nets == ("VIN", "VIN")
