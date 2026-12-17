"""A transient current excess needs a reviewed time bound."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.electrical_simulation_models import PowerLoad

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


def test_startup_excess_requires_positive_duration():
    with pytest.raises(ValidationError, match="requires a positive duration"):
        PowerLoad(id="load", basis="Synthetic load", steady_a=1, startup_a=2, startup_s=0)


@pytest.mark.parametrize(
    "steady, startup, duration",
    ((1, 2, 0.001), (1, 1, 0), (1, 0, 0)),
)
def test_bounded_or_absent_excess_is_valid(steady, startup, duration):
    load = PowerLoad(
        id="load", basis="Synthetic load", steady_a=steady, startup_a=startup, startup_s=duration
    )
    assert load.startup_s == duration
