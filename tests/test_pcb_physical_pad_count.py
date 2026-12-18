"""Physical pad count evidence must be internally consistent."""

import pytest
from pydantic import ValidationError

from tests.design_lint_fixtures.pcb_return_paths import pad, snapshot

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.return_path_lint]


def test_partial_count_inventory_is_rejected() -> None:
    first = pad("J1.1")
    second = pad("J2.1").model_copy(update={"physical_count": None})
    with pytest.raises(ValidationError, match="counts must cover"):
        snapshot((first, second))
    assert snapshot((first,)).pads[0].physical_count == 1


def test_count_cannot_be_smaller_than_distinct_centers() -> None:
    with pytest.raises(ValidationError, match="smaller than its center count"):
        pad("J1.1", positions_nm=((0, 0), (1, 0)), physical_count=1)
