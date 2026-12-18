"""End-to-end enable deadlines span multiple reviewed sequence edges."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap, power_sequence_map_sha256
from kicad_tooling.hwrepo.power_sequence_paths import (
    power_sequence_path_bounds,
    power_sequence_path_issues,
)
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_path_support import path_deadline_data, path_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("deadline", "fails"), ((1.7, False), (1.69, True), (2, False)))
def test_path_deadline_sums_worst_case_delays(deadline: float, fails: bool) -> None:
    data = path_deadline_data()
    data["path_deadlines"][0]["latest_enable_ms"] = deadline
    sequence = PowerSequenceMap.model_validate(data)
    stage, delay = power_sequence_path_bounds(sequence, sequence.path_deadlines[0])
    assert stage == "rail-c"
    assert str(delay) == "17/10"
    assert bool(power_sequence_path_issues(sequence)) == fails
    observed = path_netlist()
    mismatches = power_sequence_mismatches(sequence, observed)
    assert bool(mismatches) == fails
    if fails:
        assert mismatches[0].stage_id == "rail-c"
        assert "path deadline" in mismatches[0].issues[0]
    changed = sequence.model_copy(update={"path_deadlines": ()})
    assert power_sequence_map_sha256(sequence) != power_sequence_map_sha256(changed)


@pytest.mark.parametrize("fault", ("unknown", "reversed", "repeated", "missing-bound"))
def test_path_requires_connected_unique_bounded_edges(fault: str) -> None:
    data = path_deadline_data()
    path = data["path_deadlines"][0]
    ids = path["dependency_ids"]
    if fault == "unknown":
        path["dependency_ids"] = (ids[0], "unknown")
    elif fault == "reversed":
        path["dependency_ids"] = tuple(reversed(ids))
    elif fault == "repeated":
        path["dependency_ids"] = (ids[0], ids[0])
    else:
        data["stages"][0]["timing"]["power_good_latest_ms"] = None
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
