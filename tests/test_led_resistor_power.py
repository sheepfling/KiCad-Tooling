"""Reviewed LED resistor dissipation bounds and controls."""

import pytest

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.led_current_range import scan_led_current_map
from kicad_tooling.hwrepo.led_resistor_power import LedResistorPowerLimit
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from tests.design_lint_fixtures.led_current import led_current_map, led_current_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="component.mapped_led_current_range_mismatch"),
]


@pytest.mark.parametrize(("allowance", "status"), ((0.01, "MATCHED"), (0.005, "OUT_OF_RANGE")))
def test_led_resistor_dissipation_is_optional_and_source_bound(
    allowance: float, status: str
) -> None:
    mapping = led_current_map()
    (item,) = mapping.leds
    limit = LedResistorPowerLimit(
        allowable_w=allowance, maximum_utilization_fraction=0.8, basis="Synthetic derated rating"
    )
    mapping = mapping.model_copy(update={"leds": (item.model_copy(update={"power_limit": limit}),)})
    observed = led_current_netlist()
    (entry,) = scan_led_current_map(mapping, observed, "a" * 64)
    assert entry.status == status
    assert entry.calculated_resistor_power_maximum_w == pytest.approx(1.5**2 / (470 * 0.95))
    assert entry.power_limit == limit
    result = evaluate(
        "synthetic-led",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-led",
            observed=observed,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(led_current_map=mapping),
    )
    if status == "OUT_OF_RANGE":
        finding = next(
            f for f in result.findings if f.rule_id == "component.mapped_led_current_range_mismatch"
        )
        assert finding.evidence["resistor_power_basis"] == ("Synthetic derated rating",)
    else:
        assert not result.findings


def test_unrequested_power_limit_keeps_legacy_evidence() -> None:
    (entry,) = scan_led_current_map(led_current_map(), led_current_netlist(), "a" * 64)
    assert entry.power_limit is None
    assert entry.calculated_resistor_power_maximum_w is None


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("device", (False, True))
def test_led_power_limit_reaches_project_gates(tmp_path, gate: str, device: bool) -> None:
    from kicad_tooling.hwrepo.contracts import read_model, write_model
    from kicad_tooling.hwrepo.project_models import ProjectTestContract
    from tests.verify_component_peer_gate_support import (
        create_component_peer_lint_project,
        run_component_peer_lint_gate,
    )

    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    mapping = led_current_map()
    (item,) = mapping.leds
    item = item.model_copy(
        update={
            "led_power_limit" if device else "power_limit": LedResistorPowerLimit(
                allowable_w=0.005, maximum_utilization_fraction=0.8, basis="Synthetic power limit"
            )
        }
    )
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"led_current_map": mapping.model_copy(update={"leds": (item,)})}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    result = run_component_peer_lint_gate(
        project,
        rule_id="component.mapped_led_current_range_mismatch",
        gate=gate,
        observed=led_current_netlist(),
        output_name=f"led-power-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(
        f for f in result.findings if f.rule_id == "component.mapped_led_current_range_mismatch"
    )
    assert finding.evidence["led_power_basis" if device else "resistor_power_basis"] == (
        "Synthetic power limit",
    )
    assert finding.evidence["netlist_sha256"] == (result.netlist_sha256,)


def test_evaluated_power_evidence_cannot_omit_calculation() -> None:
    from pydantic import ValidationError

    mapping = led_current_map()
    (item,) = mapping.leds
    limit = LedResistorPowerLimit(
        allowable_w=0.01, maximum_utilization_fraction=0.8, basis="Synthetic power limit"
    )
    mapping = mapping.model_copy(update={"leds": (item.model_copy(update={"power_limit": limit}),)})
    (entry,) = scan_led_current_map(mapping, led_current_netlist(), "a" * 64)
    payload = entry.model_dump()
    payload["calculated_resistor_power_maximum_w"] = None
    with pytest.raises(ValidationError, match="requires calculated evidence"):
        type(entry).model_validate(payload)


@pytest.mark.parametrize(
    ("source", "low", "high", "expected"),
    ((4, 1, 3, 0.004), (4, 0.5, 1, 0.003), (4, 3, 4, 0.003), (1, 2, 3, 0)),
)
def test_led_device_power_includes_interior_peak(source, low, high, expected) -> None:
    from fractions import Fraction

    from kicad_tooling.hwrepo.led_resistor_power import led_device_power_maximum

    assert float(led_device_power_maximum(source, low, high, Fraction(1000), 0)) == pytest.approx(
        expected
    )


@pytest.mark.parametrize(("allowance", "status"), ((0.01, "MATCHED"), (0.001, "OUT_OF_RANGE")))
def test_led_device_power_limit_is_independent(allowance: float, status: str) -> None:
    from kicad_tooling.hwrepo.led_resistor_power import LedPowerLimit

    mapping = led_current_map()
    (item,) = mapping.leds
    limit = LedPowerLimit(
        allowable_w=allowance, maximum_utilization_fraction=0.8, basis="Synthetic LED rating"
    )
    mapping = mapping.model_copy(
        update={"leds": (item.model_copy(update={"led_power_limit": limit}),)}
    )
    (entry,) = scan_led_current_map(mapping, led_current_netlist(), "a" * 64)
    assert entry.status == status
    assert entry.calculated_led_power_maximum_w == pytest.approx(1.8 * 1.5 / (470 * 0.95))
    assert entry.calculated_resistor_power_maximum_w is None
    result = evaluate(
        "synthetic-led",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-led",
            observed=led_current_netlist(),
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(led_current_map=mapping),
    )
    if status == "OUT_OF_RANGE":
        finding = next(
            f for f in result.findings if f.rule_id == "component.mapped_led_current_range_mismatch"
        )
        assert finding.evidence["led_power_basis"] == ("Synthetic LED rating",)
