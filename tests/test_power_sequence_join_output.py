"""All-of output validity includes the final stage's reviewed settling bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_join_support import join_deadline_data, join_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    ("earliest", "latest", "fails"),
    ((0.9, 2.2, False), (0.91, 2.2, True), (0.9, 2.19, True)),
)
def test_join_output_window(earliest: float, latest: float, fails: bool) -> None:
    data = join_deadline_data()
    data["join_deadlines"][0].update(
        output_settling_min_ms=0.1,
        output_settling_max_ms=0.3,
        output_valid_earliest_ms=earliest,
        output_valid_latest_ms=latest,
        output_valid_basis="Synthetic final-stage settling",
    )
    sequence = PowerSequenceMap.model_validate(data)
    mismatches = power_sequence_mismatches(sequence, join_netlist())
    assert bool(mismatches) == fails
    if fails:
        assert "all-of output valid" in mismatches[0].issues[0]


@pytest.mark.parametrize(
    "fields",
    (
        {"output_settling_min_ms": 0.1},
        {"output_valid_basis": "Synthetic"},
        {
            "output_settling_min_ms": 0.4,
            "output_settling_max_ms": 0.3,
            "output_valid_earliest_ms": 1,
            "output_valid_latest_ms": 2,
            "output_valid_basis": "Synthetic",
        },
    ),
)
def test_join_output_requires_complete_bounds(fields: dict[str, float | str]) -> None:
    data = join_deadline_data()
    data["join_deadlines"][0].update(fields)
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)
