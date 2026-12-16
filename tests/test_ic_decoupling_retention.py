"""Check project-authored capacitance retention for mapped IC decoupling."""

from decimal import Decimal
from hashlib import sha256

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_ic_decoupling_candidate_evidence import (
    IcDecouplingFindingEvidence,
    ic_decoupling_total_pf,
    review_ic_decoupling_requirement,
)
from kicad_tooling.hwrepo.ic_decoupling_models import IcDecouplingCapacitorRequirement
from kicad_tooling.hwrepo.models import DesignLintPolicy
from tests.design_lint_fixtures import coach
from tests.design_lint_fixtures.ic_decoupling import ic_decoupling_map, ic_decoupling_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]
RULE = "power.ic_decoupling_below_project_minimum"


@pytest.mark.design_lint_rule(rule_id=RULE)
@pytest.mark.parametrize("fraction", (0.5, 1.0))
def test_authored_retention_changes_effective_total(fraction: float) -> None:
    mapping = ic_decoupling_map(("C1", "C2"))
    (requirement,) = mapping.requirements
    first, second = requirement.capacitors
    requirement = requirement.model_copy(
        update={
            "capacitors": (
                first.model_copy(update={"retained_capacitance_fraction": fraction}),
                second,
            )
        }
    )
    mapping = mapping.model_copy(update={"requirements": (requirement,)})
    report = evaluate(
        "synthetic-retention",
        coach(ic_decoupling_netlist(("100nF", "25nF"))),
        DesignLintPolicy(ic_decoupling_map=mapping),
    )
    findings = tuple(f for f in report.findings if f.rule_id == RULE)
    assert len(findings) == int(fraction == 0.5)
    if findings:
        assert Decimal(findings[0].evidence["effective_total_capacitance_pf"][0]) == 75_000
        assert findings[0].evidence["retained_capacitance_fractions"] == ("C1=0.5", "C2=1")


@pytest.mark.parametrize("fraction", (0, -0.1, 1.1, float("nan"), float("inf")))
def test_retention_rejects_invalid_fractions(fraction: float) -> None:
    with pytest.raises(ValidationError):
        IcDecouplingCapacitorRequirement(
            reference="C1",
            expected_symbol="Device:C",
            expected_footprint="Synthetic:0603",
            power_pin="C1.1",
            return_pin="C1.2",
            retained_capacitance_fraction=fraction,
        )


@pytest.mark.design_lint_rule(rule_id=RULE)
def test_default_retention_preserves_legacy_digest() -> None:
    mapping = ic_decoupling_map()
    observed = ic_decoupling_netlist()
    (requirement,) = mapping.requirements
    review = review_ic_decoupling_requirement(observed, requirement)
    source = IcDecouplingFindingEvidence(
        observed, mapping, requirement.id, review, ic_decoupling_total_pf(review), Decimal(100_000)
    )
    legacy = mapping.model_dump_json(
        exclude={
            "excluded_pins": True,
            "review_all_ics": True,
            "excluded_ics": True,
            "requirements": {
                0: {
                    "expected_ic_part_id": True,
                    "expected_power_function": True,
                    "return_pin": True,
                    "expected_return_function": True,
                    "expected_return_type": True,
                    "capacitors": {
                        0: {
                            "retained_capacitance_fraction",
                            "capacitance_bounds",
                            "expected_part_id",
                            "voltage_envelope",
                            "expected_power_function",
                            "expected_return_function",
                        }
                    },
                }
            },
        }
    )
    assert source.requirement_sha256 == sha256(legacy.encode()).hexdigest()
