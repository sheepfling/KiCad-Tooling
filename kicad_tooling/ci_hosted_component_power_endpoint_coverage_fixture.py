"""Verify native synthetic IC power endpoint coverage controls."""

from __future__ import annotations

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_support import HostedLog
from .hwrepo.design_lint_power_connectivity_coverage_models import (
    PowerConnectivityCoverageConfiguration,
)
from .hwrepo.design_lint_power_input_coverage_review import (
    fitted_ic_power_input_coverage_configuration_candidates,
)
from .hwrepo.design_lint_power_output_coverage_review import (
    fitted_ic_power_output_coverage_configuration_candidates,
)
from .hwrepo.evidence import digest
from .hwrepo.netlist_contract_models import NetlistContract
from .hwrepo.power_connectivity_ic_input_coverage import (
    power_connectivity_ic_input_coverage_check,
)
from .hwrepo.power_connectivity_ic_output_coverage import (
    power_connectivity_ic_output_coverage_check,
)
from .hwrepo.power_connectivity_models import (
    PowerConnectivityAnalysis,
    PowerConnectivityRailRequirement,
    PowerLoadConnectivityRequirement,
    PowerPinEndpointRequirement,
    PowerSourceGroupRequirement,
)


def _ic_power_output_connectivity_requirement(
    observed: NetlistContract,
    *,
    omit_source_pin: str | None = None,
) -> PowerConnectivityAnalysis:
    """Build a native fixture source map with an optional omitted IC output."""

    def endpoint(pin: str) -> PowerPinEndpointRequirement:
        reference = pin.rsplit(".", maxsplit=1)[0]
        component = observed.components[reference]
        return PowerPinEndpointRequirement(
            id=pin,
            reference=reference,
            symbol=observed.component_symbols[reference],
            footprint=component.footprint,
            pins=(pin,),
        )

    output_net = next(
        net for net, pins in observed.nets.items() if any(pin.casefold() == "u2.1" for pin in pins)
    )
    source_pins = ("U2.1", "U1.1")
    source_pins = tuple(
        pin for pin in source_pins if pin.casefold() != (omit_source_pin or "").casefold()
    )
    return PowerConnectivityAnalysis(
        basis="Synthetic native IC power-output source coverage",
        component_power_output_coverage="required",
        rails=(
            PowerConnectivityRailRequirement(
                id="synthetic-output-rail",
                basis="Synthetic native fixture rail",
                net=output_net,
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="synthetic-output-sources",
                        basis="Synthetic source outputs and fallback pin",
                        selection="all",
                        endpoints=tuple(endpoint(pin) for pin in source_pins),
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="synthetic-output-loads",
                        basis="Synthetic native fixture loads",
                        endpoints=(endpoint("U3.1"),),
                    ),
                ),
            ),
        ),
    )


def _ic_power_input_connectivity_requirement(
    observed: NetlistContract,
    *,
    omit_input_pin: str | None = None,
) -> PowerConnectivityAnalysis:
    """Build native power-input endpoint coverage with an optional omission."""

    def endpoint(pin: str) -> PowerPinEndpointRequirement:
        reference = pin.rsplit(".", maxsplit=1)[0]
        component = observed.components[reference]
        return PowerPinEndpointRequirement(
            id=pin,
            reference=reference,
            symbol=observed.component_symbols[reference],
            footprint=component.footprint,
            pins=(pin,),
        )

    output_net = next(
        net for net, pins in observed.nets.items() if any(pin.casefold() == "u2.1" for pin in pins)
    )
    inputs_by_reference: dict[str, list[str]] = {}
    for pin, electrical_type in observed.pin_electrical_types.items():
        if (
            electrical_type.casefold() == "power_in"
            and pin.casefold() != (omit_input_pin or "").casefold()
        ):
            reference = pin.rsplit(".", maxsplit=1)[0]
            inputs_by_reference.setdefault(reference, []).append(pin)
    input_endpoints = tuple(
        PowerPinEndpointRequirement(
            id=f"{reference}-inputs",
            reference=reference,
            symbol=observed.component_symbols[reference],
            footprint=observed.components[reference].footprint,
            pins=tuple(sorted(pins, key=lambda item: (item.casefold(), item))),
        )
        for reference, pins in sorted(
            inputs_by_reference.items(), key=lambda item: (item[0].casefold(), item[0])
        )
    )
    return PowerConnectivityAnalysis(
        basis="Synthetic native IC power-input endpoint coverage",
        component_power_input_coverage="required",
        rails=(
            PowerConnectivityRailRequirement(
                id="synthetic-input-rail",
                basis="Synthetic native fixture rail",
                net=output_net,
                source_groups=(
                    PowerSourceGroupRequirement(
                        id="synthetic-input-source",
                        basis="Synthetic native source endpoint",
                        selection="all",
                        endpoints=(endpoint("U2.1"),),
                    ),
                ),
                loads=(
                    PowerLoadConnectivityRequirement(
                        id="synthetic-input-loads",
                        basis="Synthetic native IC input endpoints",
                        endpoints=input_endpoints,
                    ),
                ),
            ),
        ),
    )


def verify_component_power_endpoint_coverage_fixture(
    context: ComponentRatingFixtureContext,
    observed: NetlistContract,
    log: HostedLog,
) -> None:
    """Check omitted-endpoint faults and complete controls for IC power pins."""
    if not {"U1.1", "U2.1", "U3.1"} <= set(observed.nets.get("5V", ())):
        raise ValueError("Native output-coverage control lost its shared synthetic 5V net")

    output_control = power_connectivity_ic_output_coverage_check(
        _ic_power_output_connectivity_requirement(observed), observed
    )
    output_fault = power_connectivity_ic_output_coverage_check(
        _ic_power_output_connectivity_requirement(observed, omit_source_pin="U2.1"), observed
    )
    if (
        output_control.status != "PASS"
        or output_fault.status != "NOT_CONFIGURED"
        or "U2.1" not in output_fault.detail
    ):
        raise ValueError("Native IC power-output endpoint coverage fault/control did not match")

    input_control = power_connectivity_ic_input_coverage_check(
        _ic_power_input_connectivity_requirement(observed), observed
    )
    input_fault = power_connectivity_ic_input_coverage_check(
        _ic_power_input_connectivity_requirement(observed, omit_input_pin="U3.2"), observed
    )
    if (
        input_control.status != "PASS"
        or input_fault.status != "NOT_CONFIGURED"
        or "U3.2" not in input_fault.detail
    ):
        raise ValueError("Native IC power-input endpoint coverage fault/control did not match")

    native_netlist_path = context.output / "supply-range.control.first.netlist.xml"
    unconfigured_review = fitted_ic_power_input_coverage_configuration_candidates(
        observed,
        PowerConnectivityCoverageConfiguration(
            status="missing",
            native_netlist_sha256=digest(native_netlist_path),
        ),
    )
    native_input_pins = {
        item.evidence["reference"][0]: item.evidence["native_power_input_pins"]
        for item in unconfigured_review
    }
    if native_input_pins != {"U1": ("U1.1", "U1.2"), "U3": ("U3.1", "U3.2")}:
        raise ValueError(
            "Native IC power-input inventory review did not identify the fitted inputs"
        )
    output_coverage_review = fitted_ic_power_output_coverage_configuration_candidates(
        observed,
        PowerConnectivityCoverageConfiguration(
            status="missing",
            native_netlist_sha256=digest(native_netlist_path),
        ),
    )
    native_output_pins = {
        item.evidence["reference"][0]: item.evidence["native_power_output_pins"]
        for item in output_coverage_review
    }
    if not native_output_pins or any(
        pins == ("unavailable",) for pins in native_output_pins.values()
    ):
        raise ValueError("Native IC power-output inventory review found no exact output pins")

    version = context.config.kicad_version
    project = context.project
    log.event(
        "component-power-output-connectivity-fixture/omitted-source-endpoint",
        "PASS",
        project=project,
        kicad_version=version,
        missing_endpoint="U2.1",
        coverage_status=output_fault.status,
        repeatable="true",
    )
    log.event(
        "component-power-output-connectivity-fixture/complete-source-map",
        "PASS",
        project=project,
        kicad_version=version,
        native_power_output="U2.1",
        coverage_status=output_control.status,
        repeatable="true",
    )
    log.event(
        "component-power-input-connectivity-fixture/omitted-endpoint",
        "PASS",
        project=project,
        kicad_version=version,
        missing_endpoint="U3.2",
        coverage_status=input_fault.status,
        repeatable="true",
    )
    log.event(
        "component-power-input-connectivity-fixture/complete-endpoints",
        "PASS",
        project=project,
        kicad_version=version,
        mapped_power_in_pins=str(
            sum(kind.casefold() == "power_in" for kind in observed.pin_electrical_types.values())
        ),
        coverage_status=input_control.status,
        repeatable="true",
    )
    log.event(
        "component-power-input-coverage-review-fixture/unconfigured-coverage-prompt",
        "PASS",
        project=project,
        kicad_version=version,
        finding_rule="power.ic_power_input_coverage_unconfigured",
        fitted_ic_power_input_pins=repr(native_input_pins),
        native_netlist_sha256=digest(native_netlist_path),
        repeatable="true",
    )
    log.event(
        "component-power-output-coverage-review-fixture/unconfigured-coverage-prompt",
        "PASS",
        project=project,
        kicad_version=version,
        finding_rule="power.ic_power_output_coverage_unconfigured",
        fitted_ic_power_output_pins=repr(native_output_pins),
        native_netlist_sha256=digest(native_netlist_path),
        repeatable="true",
    )
