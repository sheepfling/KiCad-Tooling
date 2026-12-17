"""Verify discharge bypass screening against repeated synthetic native exports."""

import hashlib
import json

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_support import HostedLog
from .hwrepo.capacitor_discharge_path_models import CapacitorDischargeResistor
from .hwrepo.capacitor_discharge_time_models import CapacitorDischargeTime
from .hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
from .hwrepo.component_rating_models import (
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from .hwrepo.component_voltage_ratings import component_voltage_rating_checks
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist


def verify_discharge_bypass(context: ComponentRatingFixtureContext, log: HostedLog) -> None:
    fixture = context.fixture_root / "discharge-bypass.kicad_sch"
    expected_hash = "2cdd75ba0727857c279d93882dec6a8f9395d7abd09db99bf1feedd27dc58268"
    if digest(fixture) != expected_hash:
        raise ValueError("Discharge bypass fixture differs from reviewed source")
    observed = read_netlist(context.output / "discharge-bypass.first.netlist.xml")
    if observed != read_netlist(context.output / "discharge-bypass.repeat.netlist.xml"):
        raise ValueError("Discharge bypass native exports differ")
    normalized = hashlib.sha256(
        json.dumps(
            observed.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    for case, maximum, expected in (("control", 0.1, "PASS"), ("fault", 0.2, "FAIL")):
        envelope = CapacitorDischargeTime(
            maximum_effective_capacitance_f=0.001,
            maximum_discharge_resistance_ohm=200,
            maximum_initial_voltage_v=12,
            target_voltage_v=2,
            allowable_duration_s=1,
            capacitance_basis="Synthetic",
            resistance_basis="Synthetic",
            voltage_basis="Synthetic",
            duration_basis="Synthetic",
            resistor=CapacitorDischargeResistor(
                reference="R1",
                expected_symbol="Device:R",
                expected_footprint="Synthetic:R",
                expected_part_id="RES-SYNTHETIC",
                pins=("R1.1", "R1.2"),
            ),
            bypass=CapacitorResistiveBypass(
                maximum_resistance_ohm=maximum, basis="Synthetic bound"
            ),
        )
        requirement = ComponentVoltageRatingRequirement(
            id="discharge",
            reference="C1",
            expected_symbol="Device:C",
            expected_footprint="Synthetic:0603",
            expected_part_id="CAP-0603-16V",
            pins=("C1.1", "C1.2"),
            nets=("VINPUT", "GND"),
            rated_working_voltage_v=24,
            maximum_expected_voltage_v=15,
            maximum_utilization_fraction=0.8,
            rating_source="Synthetic",
            rating_conditions="Synthetic",
            stress_basis="Synthetic",
            discharge_time=envelope,
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(basis="Synthetic", requirements=(requirement,)), observed
        )
        path = next(c for c in checks if c.id.endswith("/discharge-path"))
        bypass = next(c for c in checks if c.id.endswith("/discharge-bypass"))
        duration = next(c for c in checks if c.id.endswith("/discharge-time"))
        if (
            path.status != "PASS"
            or bypass.status != expected
            or duration.status != ("PASS" if expected == "PASS" else "NOT_APPLICABLE")
        ):
            raise ValueError("Native discharge bypass control did not match expected checks")
        log.event(
            f"capacitor-discharge-bypass-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=expected_hash,
            normalized_netlist_sha256=normalized,
            bypass_status=bypass.status,
            discharge_time_status=duration.status,
        )
    if digest(fixture) != expected_hash:
        raise ValueError("Discharge bypass fixture changed during export")
