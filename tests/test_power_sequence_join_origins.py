"""Independently enabled roots require reviewed common-event offsets."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_joins import power_sequence_join_bounds
from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.power_sequence_join_support import independent_roots_data, join_deadline_data

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def test_independent_roots_use_common_event_offsets() -> None:
    sequence = PowerSequenceMap.model_validate(independent_roots_data())
    stage, earliest, latest = power_sequence_join_bounds(sequence, sequence.join_deadlines[0])
    assert (stage, str(earliest), str(latest)) == ("rail-c", "1", "23/10")


@pytest.mark.parametrize("fault", ("missing", "extra", "reversed", "duplicate", "no-origin"))
def test_invalid_root_offsets_are_rejected(fault: str) -> None:
    data = independent_roots_data()
    origins = data["join_deadlines"][0]["origins"]
    if fault == "missing":
        origins["offsets"] = origins["offsets"][:1]
    elif fault == "extra":
        origins["offsets"][1]["path_id"] = "other"
    elif fault == "reversed":
        origins["offsets"][1]["earliest_ms"] = 0.5
    elif fault == "duplicate":
        origins["offsets"][1]["path_id"] = "STARTUP"
    else:
        del data["join_deadlines"][0]["origins"]
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)


def test_shared_root_requires_consistent_offsets() -> None:
    data = join_deadline_data()
    data["join_deadlines"][0]["origins"] = independent_roots_data()["join_deadlines"][0]["origins"]
    with pytest.raises(ValidationError, match="agree"):
        PowerSequenceMap.model_validate(data)
