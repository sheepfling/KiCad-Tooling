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


def test_native_connected_pad_groups_must_be_transitive() -> None:
    first = pad("J1.1", connected=("J1.1", "J2.1"))
    middle = pad("J2.1", connected=("J1.1", "J2.1", "J3.1"))
    last = pad("J3.1", connected=("J2.1", "J3.1"))
    with pytest.raises(ValidationError, match="groups must be transitive"):
        snapshot((first, middle, last))
    group = ("J1.1", "J2.1", "J3.1")
    assert len(snapshot(tuple(pad(pin, connected=group) for pin in group)).pads) == 3
