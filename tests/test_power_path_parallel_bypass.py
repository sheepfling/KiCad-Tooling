"""Direct parallel resistors across a mapped power path."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.power_path_models import PowerPathMap, power_path_map_sha256
from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.test_power_path_resistive_bypass import resistive_map, resistive_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


def test_parallel_power_path_requires_opt_in_and_changes_digest() -> None:
    mapping = resistive_map()
    path = mapping.paths[0].model_copy(update={"low_resistance_bypass_parallel_direct": True})
    parallel = mapping.model_copy(update={"paths": (path,)})
    observed = resistive_netlist(value="0R8")
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "R10": observed.components["R9"]},
            "component_symbols": {**observed.component_symbols, "R10": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R10": ("1", "2")},
            "nets": {
                **observed.nets,
                "VIN": (*observed.nets["VIN"], "R10.1"),
                "VLOAD": (*observed.nets["VLOAD"], "R10.2"),
            },
        }
    )
    path = path.model_copy(update={"low_resistance_bypass_max_ohms": 0.5})
    mapping = mapping.model_copy(
        update={
            "paths": (path.model_copy(update={"low_resistance_bypass_parallel_direct": False}),)
        }
    )
    parallel = parallel.model_copy(update={"paths": (path,)})
    assert not power_path_mismatches(mapping, observed)
    (finding,) = power_path_mismatches(parallel, observed)
    assert any("0.4 ohm direct parallel bridge" in issue for issue in finding.issues)
    assert power_path_map_sha256(mapping) != power_path_map_sha256(parallel)


def test_parallel_power_path_requires_direct_enabled_review() -> None:
    raw = resistive_map().model_dump()
    raw["paths"][0]["low_resistance_bypass_parallel_direct"] = True
    raw["paths"][0]["low_resistance_bypass_max_parts"] = 2
    with pytest.raises(ValidationError, match="direct-only scope"):
        PowerPathMap.model_validate(raw)


@pytest.mark.template_checkout
@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_parallel_power_path_reaches_project_gates(tmp_path, gate: str) -> None:
    from kicad_tooling.hwrepo.contracts import read_model, write_model
    from kicad_tooling.hwrepo.models import DesignLintPolicy, ProjectTestContract
    from tests.verify_component_peer_gate_support import (
        create_component_peer_lint_project,
        run_component_peer_lint_gate,
    )

    project = create_component_peer_lint_project(tmp_path / "repository")
    mapping = resistive_map()
    path = mapping.paths[0].model_copy(
        update={
            "low_resistance_bypass_parallel_direct": True,
            "low_resistance_bypass_max_ohms": 0.5,
        }
    )
    mapping = mapping.model_copy(update={"paths": (path,)})
    observed = resistive_netlist(value="0R8")
    observed = observed.model_copy(
        update={
            "components": {**observed.components, "R10": observed.components["R9"]},
            "component_symbols": {**observed.component_symbols, "R10": "Device:R"},
            "component_pin_numbers": {**observed.component_pin_numbers, "R10": ("1", "2")},
            "nets": {
                **observed.nets,
                "VIN": (*observed.nets["VIN"], "R10.1"),
                "VLOAD": (*observed.nets["VLOAD"], "R10.2"),
            },
        }
    )
    contract_path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint or DesignLintPolicy()
    write_model(
        contract_path,
        contract.model_copy(
            update={"design_lint": policy.model_copy(update={"power_path_map": mapping})}
        ),
    )
    report = run_component_peer_lint_gate(
        project,
        rule_id="power.mapped_series_path_mismatch",
        gate=gate,
        observed=observed,
        output_name=f"parallel-path-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    assert any(
        "0.4 ohm direct parallel bridge" in issue
        for finding in report.findings
        for issue in finding.evidence.get("issues", ())
    )


def test_named_direct_bypass_is_not_reported_twice() -> None:
    mapping = resistive_map()
    path = mapping.paths[0].model_copy(
        update={
            "low_resistance_bypass_parallel_direct": True,
            "forbidden_bypass_references": ("R9",),
        }
    )
    mapping = mapping.model_copy(update={"paths": (path,)})
    (finding,) = power_path_mismatches(mapping, resistive_netlist(value="0R5"))
    assert len(finding.issues) == 1
    assert "R9 bridges" in finding.issues[0]
