"""Final output validity includes settling after the ordered enable path."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from kicad_tooling.hwrepo.power_sequence_paths import power_sequence_path_issues
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_path_support import path_deadline_data, path_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(("deadline", "fails"), ((1.99, True), (2.0, False), (2.1, False)))
def test_final_output_deadline_includes_settling(deadline: float, fails: bool) -> None:
    data = path_deadline_data()
    data["path_deadlines"][0].update(
        final_output_valid_max_after_enable_ms=0.3,
        output_valid_deadline_ms=deadline,
        output_valid_basis="Synthetic final-stage settling bound",
    )
    sequence = PowerSequenceMap.model_validate(data)
    assert bool(power_sequence_path_issues(sequence)) == fails
    mismatches = power_sequence_mismatches(sequence, path_netlist())
    assert bool(mismatches) == fails
    if fails:
        assert mismatches[0].stage_id == "rail-c"
        assert "output-valid deadline" in mismatches[0].issues[0]


@pytest.mark.parametrize(
    "fields",
    (
        {"final_output_valid_max_after_enable_ms": 0.3},
        {"output_valid_deadline_ms": 2},
        {"output_valid_basis": "Synthetic basis"},
    ),
)
def test_output_deadline_requires_complete_bounds(fields: dict[str, float | str]) -> None:
    data = path_deadline_data()
    data["path_deadlines"][0].update(fields)
    with pytest.raises(ValidationError, match="settling bound and basis"):
        PowerSequenceMap.model_validate(data)


def test_path_can_use_maximum_propagation_without_local_deadline() -> None:
    data = path_deadline_data()
    for dependency in data["dependencies"]:
        dependency["timing"].pop("enable_deadline_ms")
    sequence = PowerSequenceMap.model_validate(data)
    assert not power_sequence_path_issues(sequence)
