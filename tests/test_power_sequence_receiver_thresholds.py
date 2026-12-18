"""Receiver low and high thresholds must describe an ordered logic window."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap
from tests.test_power_sequence_sink import _data

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.design_lint_rule(rule_id="power.mapped_sequence_dependency_mismatch")
@pytest.mark.parametrize(("high", "valid"), ((0.4, True), (0.3, False)))
def test_receiver_logic_window(high, valid):
    data = _data()
    data["dependencies"][0]["receiver_voltage"] = {
        "high_required_v": high,
        "absolute_maximum_v": 3.3,
        "source": "Synthetic receiver",
        "conditions": "Enabled",
    }
    if valid:
        assert PowerSequenceMap.model_validate(data)
    else:
        with pytest.raises(ValidationError, match="Receiver low threshold"):
            PowerSequenceMap.model_validate(data)
