"""All-of joins use the latest arriving reviewed path at both bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_joins import (
    power_sequence_join_bounds,
    power_sequence_join_issues,
)
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_join_support import join_deadline_data, join_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("latest", "earliest", "fails"),
    ((1.9, 0.8, False), (1.89, 0.8, True), (1.9, 0.81, True), (2, 0.7, False)),
)
def test_join_waits_for_all_paths(latest: float, earliest: float, fails: bool) -> None:
    data = join_deadline_data()
    data["join_deadlines"][0].update(latest_enable_ms=latest, earliest_enable_ms=earliest)
    sequence = PowerSequenceMap.model_validate(data)
    stage, minimum, maximum = power_sequence_join_bounds(sequence, sequence.join_deadlines[0])
    assert (stage, str(minimum), str(maximum)) == ("rail-c", "4/5", "19/10")
    assert bool(power_sequence_join_issues(sequence)) == fails
    mismatches = power_sequence_mismatches(sequence, join_netlist())
    assert bool(mismatches) == fails
    if fails:
        assert mismatches[0].stage_id == "rail-c"
        assert "all-of enable" in mismatches[0].issues[0]


@pytest.mark.parametrize("fault", ("unknown", "duplicate", "different-root", "different-end"))
def test_join_requires_comparable_distinct_paths(fault: str) -> None:
    data = join_deadline_data()
    if fault == "unknown":
        data["join_deadlines"][0]["path_ids"] = ("startup", "missing")
    elif fault == "duplicate":
        data["join_deadlines"][0]["path_ids"] = ("startup", "STARTUP")
    elif fault == "different-root":
        data["path_deadlines"][1]["dependency_ids"] = ("b-to-c", "d-to-c")
    else:
        data["path_deadlines"][1]["dependency_ids"] = ("rail-a-before-rail-b", "b-to-c")
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
