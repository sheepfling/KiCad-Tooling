"""Verify charge bypass screening against repeated synthetic native exports."""

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_support import HostedLog
from .hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
from .hwrepo.capacitor_rc_charge_path_models import CapacitorChargeResistor
from .hwrepo.capacitor_resistive_bypass_models import CapacitorResistiveBypass
from .hwrepo.component_rating_models import (
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from .hwrepo.component_voltage_ratings import component_voltage_rating_checks
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist


def verify_charge_bypass(
    context: ComponentRatingFixtureContext, log: HostedLog, *, open_terminal: bool = False
) -> None:
    name = "charge-bypass-open" if open_terminal else "charge-bypass"
    fixture = context.fixture_root / f"{name}.kicad_sch"
    expected_hash = (
        "9fec3c53b7234595df2af19e4c962c3ea4f20b1a2fbe266bd1bcffa3b4a0d5e6"
        if open_terminal
        else "c0259bf711fc445e008e7d7c2f1084360e67e20ef9a6187a3e4e3d5e2e9bb012"
    )
    if digest(fixture) != expected_hash:
        raise ValueError("Charge bypass fixture differs from reviewed source")
    first = read_netlist(context.output / f"{name}.first.netlist.xml")
    if first != read_netlist(context.output / f"{name}.repeat.netlist.xml"):
        raise ValueError("Charge bypass native exports differ")
    if open_terminal and first.unconnected_nets.get("unconnected-(R2-Pad2)") != ("R2.2",):
        raise ValueError("Native open-terminal representation changed")
    import hashlib
    import json

    normalized = hashlib.sha256(
        json.dumps(
            first.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()
    cases = (
        (("open", 0.2, "NOT_RUN"),)
        if open_terminal
        else (("control", 0.1, "PASS"), ("fault", 0.2, "FAIL"))
    )
    for case, maximum, expected in cases:
        charge = CapacitorRcCharge(
            minimum_source_voltage_v=10,
            maximum_source_voltage_v=12,
            minimum_initial_voltage_v=0,
            minimum_series_resistance_ohm=100,
            maximum_series_resistance_ohm=200,
            maximum_capacitance_f=0.001,
            allowable_initial_current_a=0.12,
            target_voltage_v=8,
            allowable_charge_time_s=0.4,
            source_basis="Synthetic",
            resistance_basis="Synthetic",
            capacitance_basis="Synthetic",
            target_basis="Synthetic",
            current_basis="Synthetic",
            time_basis="Synthetic",
            resistor=CapacitorChargeResistor(
                reference="R1",
                expected_footprint="Synthetic:R",
                expected_part_id="RES-SYNTHETIC",
                pins=("R1.1", "R1.2"),
                nets=("SOURCE", "VINPUT"),
            ),
            bypass=CapacitorResistiveBypass(
                maximum_resistance_ohm=maximum, basis="Synthetic bound"
            ),
        )
        requirement = ComponentVoltageRatingRequirement(
            id="charge",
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
            rc_charge=charge,
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(basis="Synthetic", requirements=(requirement,)), first
        )
        path = next(c for c in checks if c.id.endswith("/rc-charge-path"))
        bypass = next(c for c in checks if c.id.endswith("/rc-charge-bypass"))
        time = next(c for c in checks if c.id.endswith("/rc-charge-time"))
        if (
            path.status != "PASS"
            or bypass.status != expected
            or time.status != ("PASS" if expected == "PASS" else "NOT_APPLICABLE")
        ):
            raise ValueError("Native charge bypass control did not match expected checks")
        log.event(
            f"capacitor-charge-bypass-fixture/{case}",
            "PASS",
            project=context.project,
            kicad_version=context.config.kicad_version,
            image=context.pinned,
            fixture_sha256=expected_hash,
            normalized_netlist_sha256=normalized,
            bypass_status=bypass.status,
            charge_time_status=time.status,
        )
    if digest(fixture) != expected_hash:
        raise ValueError("Charge bypass fixture changed during export")
