"""Validate repeated native exports for the synthetic series-capacitor stack."""

import hashlib
import json

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_support import HostedLog
from .hwrepo.capacitor_series_models import SeriesCapacitorMember, SeriesCapacitorSharing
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
