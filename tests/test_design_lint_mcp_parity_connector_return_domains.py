"""CLI/MCP parity for source-mapped connector return-domain review."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from mcp import Client

from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.mcp_server import create_server
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ConnectorInventoryReview,
    DesignLintPolicy,
    DesignLintReport,
    InterfacesCatalog,
    NetlistContract,
    ProjectManifest,
)
from tests.design_lint_fixtures.connector_coverage import (
    connector_supply_role_catalog,
    connector_supply_role_netlist,
    connector_supply_role_reviews,
)
from tests.electrical_parity_support import contract_netlist_xml
from tests.mcp_parity_support import parity_design_lint_policy, semantic_design_lint_report
from tests.synthetic_design_lint_project import (
    install_synthetic_netlist,
    run_design_lint_cli,
    synthetic_design_lint_project,
)

RULE_ID = "connector.mapped_return_domains_share_net"
IMPLEMENTATION_OWNER = (
    "kicad_tooling/hwrepo/connector_mapped_return_domains_shared.py#shared_return_domain_candidates"
)

pytestmark = [
    pytest.mark.parity_lint,
    pytest.mark.slow,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.evidence_lint,
]


def return_catalog(serial_voltage_domain):
    interfaces = connector_supply_role_catalog(serial_voltage_domain=serial_voltage_domain)
    return {
        key: item.model_copy(
            update={
                "pins": tuple(
                    pin.model_copy(
                        update={
                            "role": "return",
                            "voltage_domain": "signal-return"
                            if key == "usb-power"
                            else serial_voltage_domain,
                        }
                    )
                    for pin in item.pins
                )
            }
        )
        for key, item in interfaces.items()
    }


def _observed_netlist(*, common_supply: bool) -> NetlistContract:
    """Add component records needed to serialize the shared synthetic netlist."""
    base = connector_supply_role_netlist(common_supply=common_supply)
    return base.model_copy(
        update={
            "components": {
                "J1": ComponentContract(
                    value="Synthetic USB power connector",
                    footprint="Synthetic:UsbPort",
                ),
                "J2": ComponentContract(
                    value="Synthetic serial power connector",
                    footprint="Synthetic:SerialPort",
                ),
            }
        }
    )


def _install_connector_reviews(root: Path, *, serial_voltage_domain: str) -> Path:
    """Write exact source-matched interface records for the two fixture pins."""
    interfaces = return_catalog(serial_voltage_domain)
    catalog_path = root / "catalog/interfaces.json"
    write_model(
        catalog_path,
        InterfacesCatalog(
            schema_version="1",
            interfaces=tuple(sorted(interfaces.values(), key=lambda item: item.id)),
        ),
    )

    manifest_path = root / "projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": tuple(sorted(interfaces)),
                "connector_reviews": connector_supply_role_reviews(),
                "connector_inventory_review": ConnectorInventoryReview(
                    basis="Synthetic review accounts for both connector supply contacts"
                ),
            }
        ),
    )
    return catalog_path


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.parametrize(
    ("common_supply", "serial_voltage_domain", "expected_domains"),
    (
        pytest.param(
            True,
            "serial-return",
            ("serial-return", "signal-return"),
            id="distinct-domains-share-net-review",
        ),
        pytest.param(
            True,
            "signal-return",
            None,
            id="same-domain-shared-net-control",
        ),
        pytest.param(
            False,
            "serial-return",
            None,
            id="distinct-domains-separate-nets-control",
        ),
    ),
)
def test_mapped_return_domain_rule_matches_between_cli_and_mcp(
    tmp_path: Path,
    common_supply: bool,
    serial_voltage_domain: str,
    expected_domains: tuple[str, ...] | None,
) -> None:
    """Keep catalog ownership, review policy, evidence, and both surfaces aligned."""
    root, native = synthetic_design_lint_project(
        tmp_path,
        parity_design_lint_policy(DesignLintPolicy()),
    )
    interface_catalog = _install_connector_reviews(
        root,
        serial_voltage_domain=serial_voltage_domain,
    )
    observed = _observed_netlist(common_supply=common_supply)
    install_synthetic_netlist(native, contract_netlist_xml(observed))

    process = run_design_lint_cli(tmp_path, root, native)
    assert process.returncode in {0, 1}, process.stderr + process.stdout
    cli_report = DesignLintReport.model_validate_json(process.stdout)

    async def inspect_mcp() -> DesignLintReport:
        async with Client(create_server(root), mode="legacy") as client:
            result = await client.call_tool(
                "inspect_design_lint",
                {
                    "project_id": "controller",
                    "native_summary": native.relative_to(root).as_posix(),
                },
            )
            assert not result.is_error, result.content
            assert result.structured_content is not None
            return DesignLintReport.model_validate_json(json.dumps(result.structured_content))

    mcp_report = asyncio.run(inspect_mcp())

    assert semantic_design_lint_report(cli_report) == semantic_design_lint_report(mcp_report)
    assert process.returncode == (0 if cli_report.status == "PASS" else 1)
    assert cli_report.rule_catalog is not None
    catalog_rule = next(rule for rule in cli_report.rule_catalog.rules if rule.rule_id == RULE_ID)
    assert catalog_rule.implementation_owner == IMPLEMENTATION_OWNER

    coverage = cli_report.connector_coverage
    assert coverage is not None
    assert coverage.status == "COMPLETE"
    assert coverage.interface_catalog_sha256 == digest(interface_catalog)
    findings = tuple(item for item in cli_report.findings if item.rule_id == RULE_ID)
    if expected_domains is None:
        assert findings == ()
        return

    (finding,) = findings
    assert finding.mode == "review"
    assert finding.disposition == "OPEN"
    assert finding.evidence["native_shared_net"] == ("SHARED_SUPPLY",)
    assert finding.evidence["reviewed_voltage_domains"] == expected_domains
    assert finding.evidence["component_pin"] == ("J1.2", "J2.5")
    assert finding.evidence["interface_catalog_sha256"] == (digest(interface_catalog),)
