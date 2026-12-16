"""Bind optional exact part identities in mapped crystal networks."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from tests.test_crystal_networks import crystal_map, crystal_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="oscillator.crystal_load_network_mismatch"),
]


@pytest.mark.parametrize("reference", ("U1", "Y1", "C1", "C2"))
@pytest.mark.parametrize("actual", ("PART-001", "PART-002", None))
def test_crystal_exact_part_identity(reference, actual) -> None:
    mapping = crystal_map()
    (network,) = mapping.networks
    first, second = network.load_capacitors
    network = network.model_copy(
        update={
            "expected_oscillator_part_id": "PART-001",
            "expected_resonator_part_id": "PART-001",
            "load_capacitors": (
                first.model_copy(update={"expected_part_id": "PART-001"}),
                second.model_copy(update={"expected_part_id": "PART-001"}),
            ),
        }
    )
    observed = crystal_netlist()
    components = {
        ref: component.model_copy(update={"part_id": actual if ref == reference else "PART-001"})
        for ref, component in observed.components.items()
    }
    observed = observed.model_copy(update={"components": components})
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-crystal",
        observed=observed,
        netlist_sha256="a" * 64,
    )
    report = evaluate(
        "synthetic-crystal",
        coach,
        DesignLintPolicy(crystal_network_map=mapping.model_copy(update={"networks": (network,)})),
    )
    (entry,) = report.crystal_network_coverage.entries
    assert entry.status == ("COMPLETE" if actual == "PART-001" else "INCOMPLETE")
    assert entry.expected_part_ids[reference] == "PART-001"
    assert entry.observed_part_ids.get(reference) == actual
    if actual != "PART-001":
        finding = next(
            f for f in report.findings if f.rule_id == "oscillator.crystal_load_network_mismatch"
        )
        assert f"{reference}={actual or 'unknown'}" in finding.evidence["observed_part_ids"]
