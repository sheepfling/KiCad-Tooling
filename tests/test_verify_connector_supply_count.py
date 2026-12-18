"""Connected supply-count policy reaches both project verification gates."""

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import InterfacesCatalog, ProjectTestContract
from tests.verify_connector_return_distribution_support import (
    CONTRACT_PATH,
    check_all_project,
    create_project,
    verify_project,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("minimum", (1, 2))
@pytest.mark.parametrize("per_rail", (False, True))
def test_supply_count_reaches_project_gate(
    tmp_path: Path, gate: str, minimum: int, per_rail: bool
) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=2.0, split_return=False)
    catalog_path = root / "catalog/interfaces.json"
    catalog = read_model(catalog_path, InterfacesCatalog)
    interface = catalog.interfaces[0]
    pins = tuple(
        pin.model_copy(update={"role": "supply"}) if pin.number == "1" else pin
        for pin in interface.pins
    )
    write_model(
        catalog_path,
        catalog.model_copy(update={"interfaces": (interface.model_copy(update={"pins": pins}),)}),
    )
    contract_path = root / CONTRACT_PATH
    contract = read_model(contract_path, ProjectTestContract)
    policy = contract.design_lint
    assert policy is not None and policy.connector_return_distribution_map is not None
    mapping = policy.connector_return_distribution_map
    requirement = mapping.requirements[0].model_copy(
        update={
            "minimum_signal_pin_count": 1,
            **(
                {"minimum_supply_pins_by_net": {"USB1_DP": minimum}}
                if per_rail
                else {"minimum_connected_supply_pins": minimum}
            ),
        }
    )
    updated = policy.model_copy(
        update={
            "connector_return_distribution_map": mapping.model_copy(
                update={"requirements": (requirement,)}
            )
        }
    )
    write_model(contract_path, contract.model_copy(update={"design_lint": updated}))
    if gate == "verify":
        report = verify_project(root).design_lint
    else:
        _, report = check_all_project(root, "check-supply-count")
    assert report is not None
    findings = [item for item in report.findings if item.rule_id == "connector.return_distribution"]
    assert len(findings) == ((3 if minimum == 2 else 2) if per_rail else (3 if minimum == 2 else 0))
    if findings:
        if per_rail:
            assert all(
                item.evidence["minimum_supply_pins_by_net"] == (f"USB1_DP: {minimum}",)
                for item in findings
            )
        else:
            assert all(
                item.evidence["minimum_connected_supply_pins"] == ("2",) for item in findings
            )
