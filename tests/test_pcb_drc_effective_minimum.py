"""Version-bound PCB DRC minimum resolution."""

import pytest

from kicad_tooling.hwrepo.pcb_drc_effective_minimum import effective_drc_minimum_nm

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize(("configured", "expected"), ((None, 500), (0, 0), (250, 250)))
def test_explicit_floor_and_audited_default(configured: int | None, expected: int) -> None:
    assert effective_drc_minimum_nm(configured, "10.0.0", {"10.0.0": 500}) == expected


def test_unknown_version_cannot_use_a_default() -> None:
    with pytest.raises(KeyError):
        effective_drc_minimum_nm(250, "unknown", {"10.0.0": 500})
