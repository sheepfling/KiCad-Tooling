"""Explicit power-good pull-up requirements and synthetic fault controls."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_sequence_models import (
    PowerSequenceMap,
    power_sequence_map_sha256,
)
from kicad_tooling.hwrepo.power_sequences import power_sequence_mismatches
from tests.power_sequence_support import (
    RULE_ID,
    lint_report,
    power_sequence_map,
    power_sequence_netlist,
)
from tests.power_sequence_support import (
    power_sequence_pullup_netlist as _observed,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


def _mapped():
    data = power_sequence_map().model_dump()
    data["stages"][0]["power_good_pullup"] = {
        "reference": "R1",
        "footprint": "Synthetic:R0603",
        "part_id": "SYNTH-R",
        "supply_net": "VIO",
        "minimum_ohms": 4700,
        "maximum_ohms": 10000,
        "basis": "Synthetic regulator datasheet, open-drain PG application",
    }
    return PowerSequenceMap.model_validate(data)


@pytest.mark.parametrize(
    "fault",
    (
        "missing",
        "dnp",
        "wrong-symbol",
        "wrong-rail",
        "open",
        "wrong-value",
        "wrong-footprint",
        "wrong-part",
        "missing-pin",
    ),
)
def test_required_power_good_pullup_faults_reach_report(fault):
    sequence = _mapped()
    observed = _observed(fault)
    mismatches = power_sequence_mismatches(sequence, observed)
    assert len(mismatches) == 1
    assert mismatches[0].stage_id == "rail-a"
    assert "R1" in " ".join(mismatches[0].issues)
    finding = next(
        item for item in lint_report(observed, sequence).findings if item.rule_id == RULE_ID
    )
    assert finding.evidence["issues"] == mismatches[0].issues


@pytest.mark.parametrize("value", ("4k7", "10k", "4700", "6.8k"))
def test_valid_pullup_and_reversed_terminals(value):
    observed = _observed()
    components = dict(observed.components)
    components["R1"] = components["R1"].model_copy(update={"value": value})
    nets = dict(observed.nets)
    nets["GOOD_A"] = tuple(p.replace("R1.1", "R1.2") for p in nets["GOOD_A"])
    nets["VIO"] = ("R1.1",)
    observed = observed.model_copy(update={"components": components, "nets": nets})
    assert not power_sequence_mismatches(_mapped(), observed)
    assert not [
        item for item in lint_report(observed, _mapped()).findings if item.rule_id == RULE_ID
    ]


def test_unconfigured_pullup_preserves_existing_digest_and_does_not_infer():
    sequence = power_sequence_map()
    assert "power_good_pullup" not in sequence.model_dump()["stages"][0]
    assert power_sequence_map_sha256(sequence) == power_sequence_map_sha256(
        PowerSequenceMap.model_validate(sequence.model_dump())
    )
    assert not power_sequence_mismatches(sequence, power_sequence_netlist())


@pytest.mark.parametrize("fault", ("no-pg", "same-net", "same-component", "bounds", "nonfinite"))
def test_invalid_pullup_requirements_rejected(fault):
    data = _mapped().model_dump()
    stage = data["stages"][0]
    pullup = stage["power_good_pullup"]
    if fault == "no-pg":
        stage["power_good"] = None
    elif fault == "same-net":
        pullup["supply_net"] = "GOOD_A"
    elif fault == "same-component":
        pullup["reference"] = "U1"
    elif fault == "bounds":
        pullup["minimum_ohms"] = 11000
    else:
        pullup["minimum_ohms"] = float("nan")
    with pytest.raises(ValidationError):
        PowerSequenceMap.model_validate(data)


def test_shared_pullup_must_have_consistent_signal_and_identity():
    data = _mapped().model_dump()
    first = data["stages"][0]
    second = data["stages"][1]
    second["power_good"] = {
        **first["power_good"],
        "reference": "U2",
        "pin": "U2.3",
        "part_id": "SYNTH-REG-B",
        "net": "OTHER_GOOD",
    }
    second["power_good_pullup"] = first["power_good_pullup"].copy()
    with pytest.raises(ValidationError, match="Shared power-good pull-up"):
        PowerSequenceMap.model_validate(data)
    second["power_good"]["net"] = "GOOD_A"
    assert PowerSequenceMap.model_validate(data)
    second["power_good_pullup"]["maximum_ohms"] = 9000
    with pytest.raises(ValidationError, match="Shared power-good pull-up"):
        PowerSequenceMap.model_validate(data)


def test_pullup_cannot_be_a_different_mapped_regulator():
    data = _mapped().model_dump()
    data["stages"][0]["power_good_pullup"]["reference"] = "U2"
    with pytest.raises(ValidationError, match="cannot also be mapped regulator"):
        PowerSequenceMap.model_validate(data)


def test_shared_pullup_electrical_bounds_must_agree():
    data = _mapped().model_dump()
    first, second = data["stages"]
    second["power_good"] = {
        **first["power_good"],
        "reference": "U2",
        "pin": "U2.3",
        "part_id": "SYNTH-REG-B",
    }
    second["power_good_pullup"] = {
        **first["power_good_pullup"],
        "supply_voltage": {
            "minimum_v": 3,
            "maximum_v": 3.3,
            "maximum_drop_v": 0,
            "source": "Synthetic supply",
            "conditions": "Static",
        },
    }
    with pytest.raises(ValidationError, match="Shared power-good pull-up"):
        PowerSequenceMap.model_validate(data)
    first["power_good_pullup"] = second["power_good_pullup"].copy()
    assert PowerSequenceMap.model_validate(data)
