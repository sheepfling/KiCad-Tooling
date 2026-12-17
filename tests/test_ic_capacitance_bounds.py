"""Reviewed tolerance, bias and temperature bounds for mapped decoupling."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.ic_capacitance_bounds import IcCapacitanceBounds
from kicad_tooling.hwrepo.ic_decoupling_models import IcDecouplingCapacitorRequirement
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]
RULE = "power.ic_decoupling_below_project_minimum"


def bounded_map():
    mapping = ic_decoupling_map()
    requirement = mapping.requirements[0]
    capacitor = requirement.capacitors[0].model_copy(
        update={
            "capacitance_bounds": IcCapacitanceBounds(
                tolerance_fraction=0.9,
                bias_fraction=0.5,
                temperature_fraction=0.8,
                basis="Synthetic sequential worst-case bounds at reviewed operating conditions",
            )
        }
    )
    return mapping.model_copy(
        update={
            "requirements": (
                requirement.model_copy(
                    update={"capacitors": (capacitor,), "minimum_total_capacitance_pf": 90_000}
                ),
            )
        }
    )


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("nominal,expected", ((250, False), (249, True)))
def test_effective_capacitance_uses_all_reviewed_factors(nominal, expected):
    report = evaluate(
        "synthetic-bounds",
        coach(ic_decoupling_netlist((f"{nominal}nF",))),
        DesignLintPolicy(ic_decoupling_map=bounded_map()),
    )
    findings = tuple(f for f in report.findings if f.rule_id == RULE)
    assert bool(findings) == expected
    if expected:
        assert Decimal(findings[0].evidence["effective_total_capacitance_pf"][0]) == 89640
        assert "bias=0.5" in findings[0].evidence["capacitance_bounds_C1"]


def test_bounds_reject_invalid_factors_and_double_counting():
    values = bounded_map().requirements[0].capacitors[0].model_dump()
    for factor in (0, -1, 1.01, float("nan"), float("inf")):
        with pytest.raises(ValidationError):
            IcCapacitanceBounds.model_validate(
                {**values["capacitance_bounds"], "bias_fraction": factor}
            )
    with pytest.raises(ValidationError, match="either a combined"):
        IcDecouplingCapacitorRequirement.model_validate(
            {**values, "retained_capacitance_fraction": 0.8}
        )


def test_retention_is_independent_of_caller_decimal_context() -> None:
    from decimal import ROUND_UP, Inexact, localcontext

    from kicad_tooling.hwrepo.ic_capacitance_retention import capacitor_retention

    capacitor = (
        bounded_map()
        .requirements[0]
        .capacitors[0]
        .model_copy(
            update={
                "capacitance_bounds": IcCapacitanceBounds(
                    tolerance_fraction=0.8123456789012345,
                    bias_fraction=0.7123456789012345,
                    temperature_fraction=0.9123456789012345,
                    basis="Synthetic sequential bounds",
                )
            }
        )
    )
    expected = capacitor_retention(capacitor)
    with localcontext() as context:
        context.prec = 2
        context.rounding = ROUND_UP
        context.traps[Inexact] = True
        assert capacitor_retention(capacitor) == expected


def test_decoupling_total_ignores_caller_decimal_settings() -> None:
    from decimal import ROUND_UP, Inexact, localcontext

    from kicad_tooling.hwrepo.design_lint_ic_decoupling_candidate_evidence import (
        ic_decoupling_total_pf,
        review_ic_decoupling_requirement,
    )

    mapping = bounded_map()
    review = review_ic_decoupling_requirement(
        ic_decoupling_netlist(("123.456789nF",)), mapping.requirements[0]
    )
    expected = ic_decoupling_total_pf(review)
    assert expected is not None
    with localcontext() as context:
        context.prec = 3
        context.rounding = ROUND_UP
        context.traps[Inexact] = True
        assert ic_decoupling_total_pf(review) == expected
