"""All-of propagation is added after the last input arrives."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_joins import power_sequence_join_bounds
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_join_support import join_deadline_data, join_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("earliest", "latest", "fails"), ((0.9, 2.1, False), (0.91, 2.1, True), (0.9, 2.09, True))
)
def test_join_propagation_window(earliest: float, latest: float, fails: bool) -> None:
    data = join_deadline_data()
    join = data["join_deadlines"][0]
    join.update(
        propagation={"minimum_ms": 0.1, "maximum_ms": 0.2, "basis": "Synthetic control delay"},
        earliest_enable_ms=earliest,
        latest_enable_ms=latest,
    )
    sequence = PowerSequenceMap.model_validate(data)
    stage, minimum, maximum = power_sequence_join_bounds(sequence, sequence.join_deadlines[0])
    assert (stage, str(minimum), str(maximum)) == ("rail-c", "9/10", "21/10")
    assert bool(power_sequence_mismatches(sequence, join_netlist())) == fails


def test_reversed_join_propagation_is_invalid() -> None:
    data = join_deadline_data()
    data["join_deadlines"][0]["propagation"] = {
        "minimum_ms": 0.2,
        "maximum_ms": 0.1,
        "basis": "Synthetic",
    }
    with pytest.raises(ValidationError, match="propagation bounds"):
        PowerSequenceMap.model_validate(data)
