"""Regress source identity and immutable regulator finding inputs."""

from __future__ import annotations

from collections.abc import MutableMapping
from types import MappingProxyType
from typing import cast

import pytest

from kicad_tooling.hwrepo.design_lint_regulator_candidate_evidence import (
    RegulatorFeedbackFindingEvidence,
)
from kicad_tooling.hwrepo.regulator_feedback_models import (
    RegulatorFeedbackCoverageEntry,
    RegulatorResistorTemperatureRequirement,
)
from tests.design_lint_evidence_fixtures import regulator_coverage

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


def test_regulator_finding_evidence_rejects_an_equal_copy_of_a_coverage_row() -> None:
    coverage = regulator_coverage("a" * 64)
    equal_copy = coverage.entries[0].model_copy()

    assert equal_copy == coverage.entries[0]
    assert equal_copy is not coverage.entries[0]
    with pytest.raises(ValueError, match="exact entry from its source report"):
        RegulatorFeedbackFindingEvidence(report=coverage, entry=equal_copy)


def test_regulator_coverage_maps_are_frozen_and_serialize_as_dicts() -> None:
    base = regulator_coverage("a" * 64).entries[0]
    nominal = {"R1": 100.0}
    tolerance = {"R1": 1.0}
    tolerance_basis = {"R1": "Synthetic resistor tolerance source"}
    temperature: dict[str, RegulatorResistorTemperatureRequirement] = {}
    pin_nets = {"R1.1": ("FB",)}
    model_data = base.model_dump()
    model_data.update(
        {
            "nominal_resistance_ohms": nominal,
            "maximum_tolerance_percent": tolerance,
            "tolerance_basis": tolerance_basis,
            "resistor_temperature_requirements": temperature,
            "pin_nets": pin_nets,
        }
    )
    entry = RegulatorFeedbackCoverageEntry.model_validate(model_data)

    temperature_requirement = RegulatorResistorTemperatureRequirement(
        maximum_absolute_temperature_coefficient_ppm_per_c=100,
        minimum_resistor_temperature_c=-40,
        maximum_resistor_temperature_c=85,
        reference_temperature_c=25,
        temperature_coefficient_basis="Synthetic coefficient bound",
        resistor_temperature_basis="Synthetic temperature source",
    )
    nominal["R1"] = 200.0
    tolerance["R1"] = 2.0
    tolerance_basis["R1"] = "Changed after validation"
    temperature["R2"] = temperature_requirement
    pin_nets["R1.1"] = ("GND",)

    assert entry.nominal_resistance_ohms == {"R1": 100.0}
    assert entry.maximum_tolerance_percent == {"R1": 1.0}
    assert entry.tolerance_basis == {"R1": "Synthetic resistor tolerance source"}
    assert entry.resistor_temperature_requirements == {}
    assert entry.pin_nets == {"R1.1": ("FB",)}

    fields = (
        "nominal_resistance_ohms",
        "maximum_tolerance_percent",
        "tolerance_basis",
        "resistor_temperature_requirements",
        "pin_nets",
    )
    serialized = entry.model_dump()

    def assign_probe(values: MutableMapping[object, object]) -> None:
        values["probe"] = object()

    for field in fields:
        values = getattr(entry, field)
        assert isinstance(values, MappingProxyType)
        with pytest.raises(TypeError):
            assign_probe(cast(MutableMapping[object, object], values))
        assert type(serialized[field]) is dict
