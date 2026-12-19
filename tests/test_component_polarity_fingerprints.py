"""Preserve terminal-to-net associations in polarity review fingerprints."""

import pytest

from kicad_tooling.hwrepo.design_lint_antiparallel_diodes import antiparallel_diode_candidates
from kicad_tooling.hwrepo.design_lint_candidate_aggregation import fingerprint
from kicad_tooling.hwrepo.design_lint_opposed_polarized_capacitors import (
    opposed_capacitor_candidates,
)
from kicad_tooling.hwrepo.design_lint_opposed_series_diodes import opposed_series_diode_candidates
from tests.test_antiparallel_diodes import antiparallel_fixture
from tests.test_opposed_polarized_capacitors import opposed_fixture
from tests.test_opposed_series_diodes import series_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize("kind", ("diodes", "capacitors", "series"))
def test_swapped_terminal_net_assignments_reopen_review(kind: str) -> None:
    if kind == "diodes":
        source = antiparallel_fixture()
        scan = antiparallel_diode_candidates
    elif kind == "capacitors":
        source = opposed_fixture()
        scan = opposed_capacitor_candidates
    else:
        source = series_fixture()
        scan = opposed_series_diode_candidates

    (original,) = scan(source)
    if kind == "series":
        nets = {**source.nets, "L": source.nets["R"], "R": source.nets["L"]}
    else:
        nets = {"A": source.nets["B"], "B": source.nets["A"]}
    (changed,) = scan(source.model_copy(update={"nets": nets}))
    assert original.subject == changed.subject
    assert fingerprint(original) != fingerprint(changed)
    (reordered,) = scan(
        source.model_copy(update={"nets": dict(reversed(list(source.nets.items())))})
    )
    assert fingerprint(original) == fingerprint(reordered)


@pytest.mark.parametrize("kind", ("zero", "low", "parallel"))
def test_swapping_one_passive_preserves_its_terminal_evidence(kind: str) -> None:
    from kicad_tooling.hwrepo.design_lint_fuse_low_resistance_bypass import (
        fuse_low_resistance_bypass_candidates,
    )
    from kicad_tooling.hwrepo.design_lint_fuse_zero_ohm_bypass import (
        fuse_zero_ohm_bypass_candidates,
    )
    from kicad_tooling.hwrepo.design_lint_parallel_fuses import parallel_fuse_candidates
    from tests.test_fuse_zero_ohm_bypass import bypass_fixture
    from tests.test_parallel_fuses import parallel_fuse_fixture

    if kind == "parallel":
        source = parallel_fuse_fixture()
        scan = parallel_fuse_candidates
    elif kind == "low":
        source = bypass_fixture(value="1R")
        scan = fuse_low_resistance_bypass_candidates
    else:
        source = bypass_fixture()
        scan = fuse_zero_ohm_bypass_candidates
    (original,) = scan(source)
    rewired = source.model_copy(update={"nets": {"A": ("F1.1", "R1.1"), "B": ("F1.2", "R1.2")}})
    (changed,) = scan(rewired)
    assert original.subject == changed.subject
    assert fingerprint(original) != fingerprint(changed)
