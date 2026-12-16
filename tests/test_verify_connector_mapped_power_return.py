"""Carry mapped supply/return sharing through both project gates."""

import hashlib
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
    DesignLintIgnore,
    InterfacePin,
    InterfaceRecord,
    InterfacesCatalog,
    ProjectManifest,
)
from tests.component_peer_power_assignment_support import peer_pin_netlist_xml
from tests.design_lint_fixtures.connector_mapped_signal_sharing import signal_sharing_netlist
from tests.verify_component_peer_gate_support import run_component_peer_lint_gate
from tests.verify_connector_peer_gate_support import (
    create_connector_peer_lint_project,
    set_connector_peer_rule_policy,
)

RULE = "connector.mapped_supply_return_share_net"
pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE),
]


def _project(path: Path) -> Path:
    root = create_connector_peer_lint_project(path)
    pins = tuple(
        InterfacePin(
            number=str(index),
            signal=role.upper(),
            role=role,
            direction="passive",
            voltage_domain=role,
            mating=role.upper(),
            orientation="straight",
            mechanical_clearance="synthetic",
        )
        for index, role in ((1, "supply"), (2, "return"))
    )
    interface = InterfaceRecord(id="synthetic-power", revision="1", pins=pins)
    write_model(
        root / "catalog/interfaces.json",
        InterfacesCatalog(schema_version="1", interfaces=(interface,)),
    )
    manifest_path = root / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": (interface.id,),
                "connector_reviews": (
                    ConnectorInterfaceReview(
                        reference="J1",
                        disposition="interface",
                        basis="Synthetic reviewed pinout",
                        interface_id=interface.id,
                        pin_map={"1": "1", "2": "2"},
                    ),
                ),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic complete inventory"
                ),
            }
        ),
    )
    return root


def _report(root, gate, *, separate=False, name="power-return"):
    observed = signal_sharing_netlist(
        first_net="SUPPLY_NODE" if separate else "SHARED",
        second_net="RETURN_NODE" if separate else "SHARED",
    )
    observed = observed.model_copy(
        update={
            "components": {
                "J1": ComponentContract(value="Synthetic port", footprint="Synthetic:Port")
            }
        }
    )
    report = run_component_peer_lint_gate(
        root,
        rule_id=RULE,
        gate=gate,
        observed=observed,
        output_name=name,
        require_peer_pin_coverage=False,
    )
    assert (
        report.netlist_sha256 == hashlib.sha256(peer_pin_netlist_xml(observed).encode()).hexdigest()
    )
    assert report.connector_coverage is not None
    assert report.connector_coverage.status == "COMPLETE"
    return report


def _findings(report):
    return tuple(item for item in report.findings if item.rule_id == RULE)


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_shared_power_return_reaches_project_gate(tmp_path, gate):
    root = _project(tmp_path / "repository")
    report = _report(root, gate)
    (finding,) = _findings(report)
    assert (finding.mode, finding.disposition) == ("review", "OPEN")
    assert finding.evidence["supply_component_pin"] == ("J1.1",)
    assert finding.evidence["return_component_pin"] == ("J1.2",)
    assert finding.evidence["interface_catalog_sha256"] == (
        hashlib.sha256((root / "catalog/interfaces.json").read_bytes()).hexdigest(),
    )
    assert not _findings(_report(root, gate, separate=True, name="separate"))


@pytest.mark.parametrize("gate", ("verify", "check_all"))
@pytest.mark.parametrize("decision", ("block", "off", "ignore"))
def test_project_policy_controls_shared_power_return(tmp_path, gate, decision):
    root = _project(tmp_path / "repository")
    baseline = _findings(_report(root, "verify"))[0]
    ignores = (
        (
            DesignLintIgnore(
                rule_id=RULE, fingerprint=baseline.fingerprint, reason="Synthetic reviewed tie"
            ),
        )
        if decision == "ignore"
        else ()
    )
    set_connector_peer_rule_policy(
        root,
        rule_id=RULE,
        mode=None if decision == "ignore" else decision,
        ignores=ignores,
        reason="Synthetic project decision",
    )
    report = _report(root, gate, name=decision)
    (finding,) = _findings(report)
    assert (
        finding.disposition == {"block": "OPEN", "off": "RULE_OFF", "ignore": "IGNORED"}[decision]
    )
    if decision == "block":
        assert finding.mode == "block"
        assert report.status == "FAIL"
