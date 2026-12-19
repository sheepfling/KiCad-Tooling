"""Verify extended capacitor bounds against the reviewed native stack."""

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_support import HostedLog
from .hwrepo.capacitor_series_models import (
    SeriesCapacitorBalanceResistor,
    SeriesCapacitorLeakageScreen,
    SeriesCapacitorMember,
    SeriesCapacitorSharing,
)
from .hwrepo.component_rating_models import (
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from .hwrepo.component_voltage_ratings import component_voltage_rating_checks
from .hwrepo.netlist_contract_models import NetlistContract


def verify_capacitor_extended_bounds(
    context: ComponentRatingFixtureContext,
    log: HostedLog,
    requirements: tuple[ComponentVoltageRatingRequirement, ...],
    members: tuple[SeriesCapacitorMember, ...],
    resistors: tuple[SeriesCapacitorBalanceResistor, ...],
    observed: NetlistContract,
    fixture_hash: str,
    normalized: str,
) -> None:
    for case, allowance, expected in (("control", 1.44, "PASS"), ("fault", 1.43, "FAIL")):
        upper = resistors[0].model_copy(
            update={
                "allowable_power_w": allowance,
                "maximum_power_utilization": 1,
                "power_rating_basis": "Synthetic derated power",
            }
        )
        group = SeriesCapacitorSharing(
            id="stack",
            members=members,
            maximum_stack_voltage_v=24,
            basis="Synthetic ideal stack",
            dc_balancing=(upper, resistors[1]),
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic DC power", requirements=requirements, series_sharing=(group,)
            ),
            observed,
        )
        power = next(c for c in checks if c.id == "capacitor-series/stack/upper/balance-power")
        if power.status != expected or power.observed != 1.44:
            raise ValueError("Native balancing power did not match the expected limit")
        log.event(
            f"capacitor-balance-power-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=fixture_hash,
            normalized_netlist_sha256=normalized,
            power_status=power.status,
        )
    for case, allowance, expected in (("control", 20, "PASS"), ("fault", 19, "FAIL")):
        upper = resistors[0].model_copy(
            update={
                "allowable_voltage_v": allowance,
                "maximum_voltage_utilization": 0.8,
                "voltage_rating_basis": "Synthetic working voltage",
            }
        )
        group = SeriesCapacitorSharing(
            id="stack",
            members=members,
            maximum_stack_voltage_v=24,
            basis="Synthetic ideal stack",
            dc_balancing=(upper, resistors[1]),
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic DC voltage", requirements=requirements, series_sharing=(group,)
            ),
            observed,
        )
        voltage = next(c for c in checks if c.id == "capacitor-series/stack/upper/balance-voltage")
        if voltage.status != expected or voltage.observed != 16:
            raise ValueError("Native balancing voltage did not match the expected limit")
        log.event(
            f"capacitor-balance-voltage-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=fixture_hash,
            normalized_netlist_sha256=normalized,
            voltage_status=voltage.status,
        )
    for case, leakage, expected in (("control", 0.0004, "PASS"), ("fault", 0.0005, "FAIL")):
        upper = resistors[0].model_copy(
            update={
                "allowable_power_w": 2.586,
                "maximum_power_utilization": 1,
                "power_rating_basis": "Synthetic power rating",
                "allowable_voltage_v": 16.08,
                "maximum_voltage_utilization": 1,
                "voltage_rating_basis": "Synthetic voltage rating",
            }
        )
        group = SeriesCapacitorSharing(
            id="stack",
            members=members,
            maximum_stack_voltage_v=24,
            basis="Synthetic ideal stack",
            dc_balancing=(upper, resistors[1]),
            leakage_screen=SeriesCapacitorLeakageScreen(
                minimum_stack_voltage_v=12,
                maximum_total_leakage_a=leakage,
                maximum_leakage_fraction=0.01,
                basis="Synthetic leakage bound",
            ),
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic leakage screen", requirements=requirements, series_sharing=(group,)
            ),
            observed,
        )
        screen = next(c for c in checks if c.id == "capacitor-series/stack/leakage-screen")
        dc = next(c for c in checks if c.id == "capacitor-series/stack/upper/dc-voltage")
        if screen.status != expected or (expected == "FAIL" and dc.status != "NOT_APPLICABLE"):
            raise ValueError("Native leakage screen did not match the expected limit")
        adjusted = next(
            c for c in checks if c.id == "capacitor-series/stack/upper/leakage-adjusted-voltage"
        )
        if expected == "FAIL" and adjusted.status != "NOT_APPLICABLE":
            raise ValueError("Native leakage-adjusted voltage must require a passing screen")
        if expected == "PASS" and adjusted.observed != 16.08:
            raise ValueError("Native leakage-adjusted voltage bound differs")
        power = next(
            c for c in checks if c.id == "capacitor-series/stack/upper/leakage-adjusted-power"
        )
        if power.status != ("PASS" if expected == "PASS" else "NOT_APPLICABLE"):
            raise ValueError("Native leakage-adjusted power bound differs")
        resistor_voltage = next(
            c
            for c in checks
            if c.id == "capacitor-series/stack/upper/leakage-adjusted-resistor-voltage"
        )
        if resistor_voltage.status != ("PASS" if expected == "PASS" else "NOT_APPLICABLE"):
            raise ValueError("Native leakage-adjusted resistor voltage bound differs")
        log.event(
            f"capacitor-leakage-screen-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=fixture_hash,
            normalized_netlist_sha256=normalized,
            leakage_status=screen.status,
            adjusted_status=adjusted.status,
            power_status=power.status,
            resistor_voltage_status=resistor_voltage.status,
        )
    for case, voltage, expected in (("control", 12.8, "PASS"), ("fault", 12.9, "FAIL")):
        upper = resistors[0].model_copy(
            update={
                "allowable_voltage_v": voltage,
                "maximum_voltage_utilization": 1,
                "voltage_rating_basis": "Synthetic voltage rating",
                "allowable_power_w": 1.6384,
                "maximum_power_utilization": 1,
                "power_rating_basis": "Synthetic power rating",
            }
        )
        group = SeriesCapacitorSharing(
            id="stack",
            members=members,
            maximum_stack_voltage_v=voltage,
            basis="Synthetic stack",
            single_short_fault_basis="Synthetic single short",
            dc_balancing=(upper, resistors[1]),
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic fault", requirements=requirements, series_sharing=(group,)
            ),
            observed,
        )
        shorts = [c for c in checks if c.id.endswith("/single-short-voltage")]
        if len(shorts) != 2 or any(c.status != expected for c in shorts):
            raise ValueError("Native single-short voltage bound differs")
        resistor_voltage = next(
            c
            for c in checks
            if c.id == "capacitor-series/stack/upper/single-short-resistor-voltage"
        )
        power = next(
            c for c in checks if c.id == "capacitor-series/stack/upper/single-short-resistor-power"
        )
        if resistor_voltage.status != "PASS" or power.status != expected:
            raise ValueError("Native single-short resistor bound differs")
        log.event(
            f"capacitor-single-short-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=fixture_hash,
            normalized_netlist_sha256=normalized,
            short_status=expected,
            resistor_voltage_status=resistor_voltage.status,
            power_status=power.status,
        )
    for case, voltage, expected in (("control", 12.8, "PASS"), ("fault", 20, "FAIL")):
        precharged = tuple(
            member.model_copy(
                update={
                    "initial_voltage_min_v": 2,
                    "initial_voltage_max_v": 3,
                    "initial_voltage_basis": "Synthetic precharge range",
                }
            )
            for member in members
        )
        group = SeriesCapacitorSharing(
            id="stack",
            members=precharged,
            maximum_stack_voltage_v=voltage,
            basis="Synthetic stack",
            dc_balancing=resistors,
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic precharge", requirements=requirements, series_sharing=(group,)
            ),
            observed,
        )
        bound = next(
            c for c in checks if c.id == "capacitor-series/stack/upper/initial-voltage-bound"
        )
        if bound.status != expected:
            raise ValueError("Native precharged voltage bound differs")
        log.event(
            f"capacitor-initial-voltage-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=fixture_hash,
            normalized_netlist_sha256=normalized,
            bound_status=bound.status,
        )
    for case, allowance, expected in (("control", 2, "PASS"), ("fault", 1.9, "FAIL")):
        precharged = tuple(
            member.model_copy(
                update={
                    "initial_voltage_min_v": 0,
                    "initial_voltage_max_v": 3,
                    "initial_voltage_basis": "Synthetic precharge range",
                }
            )
            for member in members
        )
        reverse_ratings = tuple(
            item.model_copy(
                update={
                    "maximum_expected_reverse_voltage_v": 0,
                    "allowable_reverse_voltage_v": allowance,
                    "reverse_voltage_basis": "Synthetic reverse rating",
                }
            )
            for item in requirements
        )
        group = SeriesCapacitorSharing(
            id="stack",
            members=precharged,
            maximum_stack_voltage_v=10,
            basis="Synthetic stack",
            dc_balancing=resistors,
            minimum_discharge_stack_voltage_v=0,
            discharge_basis="Synthetic monotonic discharge",
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic discharge", requirements=reverse_ratings, series_sharing=(group,)
            ),
            observed,
        )
        bound = next(
            c for c in checks if c.id == "capacitor-series/stack/upper/discharge-reverse-voltage"
        )
        if bound.status != expected or bound.observed != 2:
            raise ValueError("Native discharge reverse voltage bound differs")
        log.event(
            f"capacitor-discharge-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=fixture_hash,
            normalized_netlist_sha256=normalized,
            bound_status=bound.status,
        )
