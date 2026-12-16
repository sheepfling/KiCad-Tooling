"""Validate repeated native exports for the synthetic series-capacitor stack."""

import hashlib
import json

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
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist


def verify_capacitor_series(context: ComponentRatingFixtureContext, log: HostedLog) -> None:
    """Bind the synthetic stack comparison to repeated native netlist evidence."""
    fixture = context.fixture_root / "series-control.kicad_sch"
    fixture_hash = digest(fixture)
    if fixture_hash != "48b150482762badaa3e71d352986ee8805f6a64df4674bd663f06ae2bf80c01a":
        raise ValueError("Native series capacitor fixture differs from its reviewed source")
    observed = read_netlist(context.output / "series.first.netlist.xml")
    repeated = read_netlist(context.output / "series.repeat.netlist.xml")
    if observed != repeated:
        raise ValueError("Native series capacitor exports differ")
    normalized = hashlib.sha256(
        json.dumps(
            observed.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    requirements = tuple(
        ComponentVoltageRatingRequirement(
            id=name,
            reference=ref,
            expected_symbol="Device:C",
            expected_footprint="Synthetic:0603",
            expected_part_id="CAP-0603-16V",
            pins=(f"{ref}.1", f"{ref}.2"),
            nets=nets,
            rated_working_voltage_v=16,
            maximum_expected_voltage_v=10,
            maximum_utilization_fraction=0.8,
            rating_source="Synthetic rating",
            rating_conditions="Synthetic conditions",
            stress_basis="Synthetic DC",
        )
        for name, ref, nets in (("upper", "C1", ("VINPUT", "MID")), ("lower", "C2", ("MID", "GND")))
    )
    members = (
        SeriesCapacitorMember(
            requirement_id="upper",
            minimum_capacitance_f=1,
            maximum_capacitance_f=1,
            basis="Synthetic upper",
        ),
        SeriesCapacitorMember(
            requirement_id="lower",
            minimum_capacitance_f=1,
            maximum_capacitance_f=2,
            basis="Synthetic lower",
        ),
    )
    for case, voltage, expected in (("control", 19.2, "PASS"), ("fault", 24, "FAIL")):
        group = SeriesCapacitorSharing(
            id="stack",
            members=members,
            maximum_stack_voltage_v=voltage,
            basis="Synthetic ideal uncharged series stack",
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic series review", requirements=requirements, series_sharing=(group,)
            ),
            observed,
        )
        status = next(
            check.status for check in checks if check.id == "capacitor-series/stack/upper/voltage"
        )
        if status != expected or any(
            check.status != "PASS"
            for check in checks
            if not check.id.startswith("capacitor-series/")
        ):
            raise ValueError("Native series capacitor control did not match the expected limit")
        log.event(
            f"capacitor-series-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=fixture_hash,
            normalized_netlist_sha256=normalized,
            sharing_status=status,
        )
    if digest(fixture) != fixture_hash:
        raise ValueError("Native series capacitor fixture changed during export")
    verify_capacitor_balancing(context, log, requirements, members)


def verify_capacitor_balancing(
    context: ComponentRatingFixtureContext,
    log: HostedLog,
    requirements: tuple[ComponentVoltageRatingRequirement, ...],
    members: tuple[SeriesCapacitorMember, ...],
) -> None:
    fixture = context.fixture_root / "series-balanced-control.kicad_sch"
    fixture_hash = digest(fixture)
    if fixture_hash != "a14055924b5a745b0505b803e52b17b0f1e6bf26cd7486131f3c911009e40ed2":
        raise ValueError("Native balancing fixture differs from its reviewed source")
    observed = read_netlist(context.output / "series-balanced.first.netlist.xml")
    if observed != read_netlist(context.output / "series-balanced.repeat.netlist.xml"):
        raise ValueError("Native balancing exports differ")
    normalized = hashlib.sha256(
        json.dumps(
            observed.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    resistors = tuple(
        SeriesCapacitorBalanceResistor(
            requirement_id=name,
            reference=ref,
            expected_symbol="Device:R",
            expected_footprint="Synthetic:R",
            expected_part_id="RES-SYNTHETIC",
            pins=(f"{ref}.1", f"{ref}.2"),
            nets=nets,
            minimum_ohms=100,
            maximum_ohms=maximum,
            basis="Synthetic resistance bounds",
            negligible_leakage_basis="Synthetic negligible leakage",
        )
        for name, ref, nets, maximum in (
            ("upper", "R1", ("VINPUT", "MID"), 200),
            ("lower", "R2", ("MID", "GND"), 100),
        )
    )
    for case, voltage, expected in (("control", 19.2, "PASS"), ("fault", 24, "FAIL")):
        group = SeriesCapacitorSharing(
            id="stack",
            members=members,
            maximum_stack_voltage_v=voltage,
            basis="Synthetic ideal stack",
            dc_balancing=resistors,
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic DC sharing", requirements=requirements, series_sharing=(group,)
            ),
            observed,
        )
        status = next(
            check.status
            for check in checks
            if check.id == "capacitor-series/stack/upper/dc-voltage"
        )
        topology = next(
            check.status for check in checks if check.id == "capacitor-series/stack/topology"
        )
        if status != expected or topology != "PASS":
            raise ValueError("Native DC balancing did not match the expected limit")
        log.event(
            f"capacitor-balancing-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=fixture_hash,
            normalized_netlist_sha256=normalized,
            sharing_status=status,
        )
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
    for case, allowance, expected in (("control", 4, "PASS"), ("fault", 3.9, "FAIL")):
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
        if bound.status != expected or bound.observed != 4:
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
    if digest(fixture) != fixture_hash:
        raise ValueError("Native balancing fixture changed during export")
