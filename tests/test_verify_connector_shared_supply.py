"""Shared supply review reaches both project verification gates."""

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import InterfacesCatalog, ProjectTestContract
from tests.verify_connector_return_distribution_support import (
    CONTRACT_PATH,
    create_project,
    gate_report,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="connector.return_distribution"),
]


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("split", (False, True))
def test_shared_supply_reaches_project_gates(tmp_path, gate: str, split: bool) -> None:
    root = create_project(tmp_path / "repository", maximum_ratio=2, split_return=split)
    catalog_path = root / "catalog/interfaces.json"
    catalog = read_model(catalog_path, InterfacesCatalog)
    interface = catalog.interfaces[0]
    pins = tuple(
        pin.model_copy(update={"role": "supply"}) if pin.number == "4" else pin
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
            "minimum_connected_supply_pins": 1,
            "minimum_signal_pin_count": 3,
            "require_common_supply_net": True,
            "require_shared_supply_net": True,
            "expected_supply_connectors": ("J1", "J2", "J3"),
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
    report = gate_report(gate, root, f"shared-supply-{gate}-{split}")
    findings = tuple(f for f in report.findings if f.rule_id == "connector.return_distribution")
    assert len(findings) == (3 if split else 0), [dict(f.evidence) for f in findings]
    for finding in findings:
        assert finding.evidence["supply_peer_connectors"] == ("J1", "J2", "J3")
        assert finding.evidence["shared_supply_nets"] == ()
