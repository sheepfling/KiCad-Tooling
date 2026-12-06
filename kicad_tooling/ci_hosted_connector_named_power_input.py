"""Verify native connector named power-input alias fixtures."""

from __future__ import annotations

from .ci_hosted_connector_return_context import ConnectorReturnFixtureContext
from .hwrepo.connector_coverage import evaluate as evaluate_connector_coverage
from .hwrepo.connector_coverage_models import (
    ConnectorInterfaceReview,
    ConnectorInventoryReview,
)
from .hwrepo.design_lint_power_connectivity_coverage_models import (
    PowerConnectivityCoverageConfiguration,
)
from .hwrepo.design_lint_power_connector_supply_coverage_review import (
    connector_supply_coverage_configuration_candidates,
)
from .hwrepo.electrical_report_models import BoundElectricalInputs, ElectricalInputDigest
from .hwrepo.models import InterfacePin, InterfaceRecord
from .hwrepo.netlist_contract_models import NetlistContract
from .hwrepo.power_connectivity import power_connectivity_checks
from .hwrepo.power_connectivity_coverage import power_connectivity_connector_coverage_check
from .hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)

CASES = (
    "connector-named-power-input-open-fault",
    "connector-named-power-input-open-control",
    "connector-named-power-input-all-open-fault",
    "connector-named-power-input-divergent-fault",
)
RULE_ID = "connector.peer_power_input_open_assignment"
ALL_OPEN_RULE_ID = "connector.peer_power_input_named_all_open"
DIVERGENCE_RULE_ID = "connector.peer_power_input_named_assignment_divergence"


def verify_connector_named_power_input_cases(ctx: ConnectorReturnFixtureContext) -> None:
    """Check alias identity, native pin metadata, and the fault/control result."""
    if set(ctx.cases) != set(CASES):
        raise ValueError("Connector named power-input fixture set is incomplete")

    fault_case, control_case, all_open_case, divergent_case = CASES
    fault = ctx.reports[fault_case, "first"]
    observed_fault = ctx.observed_contracts[fault_case, "first"]
    findings = tuple(item for item in fault.findings if item.rule_id == RULE_ID)
    if (
        len(findings) != 1
        or findings[0].evidence.get("J1.1") != ("+3V3",)
        or findings[0].evidence.get("J2.1") != ()
        or observed_fault.component_symbols
        != {
            "J1": "Lint:NamedPeerPowerInputA",
            "J2": "Lint:NamedPeerPowerInputB",
        }
        or any(
            observed_fault.components[reference].part_id != "SYNTHETIC-CONNECTOR-NAMED-INPUT-001"
            for reference in ("J1", "J2")
        )
        or observed_fault.component_pin_numbers != {"J1": ("1", "2"), "J2": ("1", "2")}
        or any(
            observed_fault.pin_functions.get(f"{reference}.1") != "BIAS_IN"
            for reference in ("J1", "J2")
        )
        or any(
            observed_fault.pin_electrical_types.get(f"{reference}.1") != "power_in"
            for reference in ("J1", "J2")
        )
    ):
        raise ValueError("Connector named power-input alias fault lost native lint evidence")

    control = ctx.reports[control_case, "first"]
    observed_control = ctx.observed_contracts[control_case, "first"]
    if any(
        item.rule_id in {RULE_ID, ALL_OPEN_RULE_ID, DIVERGENCE_RULE_ID} for item in control.findings
    ) or (observed_control.nets.get("+3V3") != ("J1.1", "J2.1")):
        raise ValueError(
            "Connector named power-input common-net control changed its target-rule outcome: "
            f"findings={tuple(item.rule_id for item in control.findings)}, "
            f"assignments={observed_control.nets.get('+3V3')}"
        )

    all_open = ctx.reports[all_open_case, "first"]
    observed_all_open = ctx.observed_contracts[all_open_case, "first"]
    all_open_findings = tuple(
        item for item in all_open.findings if item.rule_id == ALL_OPEN_RULE_ID
    )
    if (
        len(all_open_findings) != 1
        or all_open_findings[0].evidence.get("J1.1") != ()
        or all_open_findings[0].evidence.get("J2.1") != ()
        or any(item.rule_id == RULE_ID for item in all_open.findings)
        or observed_all_open.component_symbols
        != {
            "J1": "Lint:NamedPeerPowerInputA",
            "J2": "Lint:NamedPeerPowerInputB",
        }
        or observed_all_open.nets.get("SIGNAL") != ("J1.2", "J2.2")
    ):
        raise ValueError("Connector all-open alias fault lost its native lint evidence")

    divergent = ctx.reports[divergent_case, "first"]
    observed_divergent = ctx.observed_contracts[divergent_case, "first"]
    divergent_findings = tuple(
        item for item in divergent.findings if item.rule_id == DIVERGENCE_RULE_ID
    )
    if (
        len(divergent_findings) != 1
        or divergent_findings[0].evidence.get("J1.1") != ("+3V3",)
        or divergent_findings[0].evidence.get("J2.1") != ("+5V",)
        or any(item.rule_id in {RULE_ID, ALL_OPEN_RULE_ID} for item in divergent.findings)
        or observed_divergent.component_symbols
        != {
            "J1": "Lint:NamedPeerPowerInputA",
            "J2": "Lint:NamedPeerPowerInputB",
        }
        or any(
            observed_divergent.components[reference].part_id
            != "SYNTHETIC-CONNECTOR-NAMED-INPUT-001"
            for reference in ("J1", "J2")
        )
        or observed_divergent.component_pin_numbers != {"J1": ("1", "2"), "J2": ("1", "2")}
        or any(
            observed_divergent.pin_functions.get(f"{reference}.1") != "BIAS_IN"
            for reference in ("J1", "J2")
        )
        or any(
            observed_divergent.pin_electrical_types.get(f"{reference}.1") != "power_in"
            for reference in ("J1", "J2")
        )
        or observed_divergent.nets.get("SIGNAL") != ("J1.2", "J2.2")
        or observed_divergent.nets.get("+3V3") != ("J1.1",)
        or observed_divergent.nets.get("+5V") != ("J2.1",)
    ):
        raise ValueError("Connector divergent power-input alias fault lost native lint evidence")

    _verify_power_contract_covers_mapped_supply_contacts(
        observed_control,
        observed_fault,
        native_netlist_hashes=ctx.netlist_hashes,
    )


def _verify_power_contract_covers_mapped_supply_contacts(
    observed_control: NetlistContract,
    observed_fault: NetlistContract,
    *,
    native_netlist_hashes: dict[tuple[str, str], str],
) -> None:
    """Check source-mapped supply coverage on exact native fault/control netlists."""
    interface_id = "synthetic-native-power-input"
    catalog_path = "catalog/interfaces.json"
    catalog_sha256 = "c" * 64
    interface = InterfaceRecord(
        id=interface_id,
        revision="native-fixture-v1",
        pins=(
            InterfacePin(
                number="1",
                signal="BIAS_IN",
                role="supply",
                direction="input",
                voltage_domain="synthetic-input",
                mating="BIAS_IN",
                orientation="straight",
                mechanical_clearance="synthetic",
            ),
            InterfacePin(
                number="2",
                signal="SIGNAL",
                role="signal",
                direction="input",
                voltage_domain="synthetic-signal",
                mating="SIGNAL",
                orientation="straight",
                mechanical_clearance="synthetic",
            ),
        ),
    )
    reviews = tuple(
        ConnectorInterfaceReview(
            reference=reference,
            disposition="interface",
            basis="Synthetic native connector pinout",
            interface_id=interface_id,
            pin_map={"1": "1", "2": "2"},
        )
        for reference in ("J1", "J2")
    )
    inventory = ConnectorInventoryReview(basis="Both synthetic connector instances are reviewed")
    inputs = BoundElectricalInputs(
        entries=(
            ElectricalInputDigest(
                source_path=catalog_path,
                source_sha256=catalog_sha256,
                roles=("connector-interface-catalog",),
            ),
        )
    )

    def coverage(observed: NetlistContract):
        return evaluate_connector_coverage(
            observed,
            (interface_id,),
            reviews,
            interfaces={interface_id: interface},
            interface_catalog_path=catalog_path,
            interface_catalog_sha256=catalog_sha256,
            inventory_review=inventory,
        )

    for case, observed in (
        ("connector-named-power-input-open-control", observed_control),
        ("connector-named-power-input-open-fault", observed_fault),
    ):
        candidates = connector_supply_coverage_configuration_candidates(
            observed,
            PowerConnectivityCoverageConfiguration(
                status="missing",
                native_netlist_sha256=native_netlist_hashes[case, "first"],
            ),
            coverage(observed),
        )
        if tuple(item.evidence["connector_reference"] for item in candidates) != (
            ("J1",),
            ("J2",),
        ):
            raise ValueError(
                "Native source-matched connector supplies need separate coverage prompts "
                f"when the power-connectivity contract is missing for {case}"
            )
        if any(
            item.evidence["native_netlist_sha256"] != (native_netlist_hashes[case, "first"],)
            for item in candidates
        ):
            raise ValueError("Native connector supply prompt lost its raw netlist digest")

    requirement = PowerConnectivityAnalysis(
        basis="Synthetic input connector supply requirement",
        rails=(
            PowerConnectivityRailRequirement(
                id="input",
                basis="Synthetic connector input rail",
                net="+3V3",
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="source",
                        basis="Synthetic fitted source connector",
                        selection="all",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="source-connector",
                                reference="J1",
                                symbol="Lint:NamedPeerPowerInputA",
                                footprint="Synthetic:Package",
                                pins=("J1.1",),
                            ),
                        ),
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="load",
                        basis="Synthetic peer connector supply contact",
                        endpoints=(
                            PowerPinEndpointRequirement(
                                id="load-connector",
                                reference="J2",
                                symbol="Lint:NamedPeerPowerInputB",
                                footprint="Synthetic:Package",
                                pins=("J2.1",),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )
    control_check = power_connectivity_connector_coverage_check(
        requirement, observed_control, coverage(observed_control), inputs
    )
    if (
        any(
            row.status != "PASS" for row in power_connectivity_checks(requirement, observed_control)
        )
        or control_check.status != "PASS"
    ):
        raise ValueError(
            "Connected native connector supply control failed the authored power map: "
            f"{control_check.detail}"
        )

    fault_check = power_connectivity_connector_coverage_check(
        requirement, observed_fault, coverage(observed_fault), inputs
    )
    if fault_check.status != "NOT_CONFIGURED" or "J2.1" not in fault_check.detail:
        raise ValueError(
            "Native open connector supply fault did not remain an explicit coverage gap: "
            f"{fault_check.detail}"
        )
