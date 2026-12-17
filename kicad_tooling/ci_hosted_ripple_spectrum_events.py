"""Record frequency-band ripple checks against a native synthetic export."""

from .ci_hosted_support import HostedLog
from .hwrepo.capacitor_ripple_spectrum_models import CapacitorRippleBand, CapacitorRippleSpectrum
from .hwrepo.component_rating_models import (
    ComponentVoltageRatingAnalysis,
    ComponentVoltageRatingRequirement,
)
from .hwrepo.component_voltage_ratings import component_voltage_rating_checks
from .hwrepo.netlist_contract_models import NetlistContract


def log_ripple_spectrum_controls(
    observed: NetlistContract,
    log: HostedLog,
    project: str,
    version: str,
    image: str,
    fixture_sha256: str,
    netlist_sha256: str,
) -> None:
    bands = tuple(
        CapacitorRippleBand(
            minimum_hz=low,
            maximum_hz=high,
            maximum_current_a_rms=current,
            maximum_esr_ohm=esr,
            basis="Synthetic band bound",
        )
        for low, high, current, esr in ((100, 200, 1, 0.1), (1000, 2000, 2, 0.05))
    )
    for case, allowance, expected in (("control", 0.375, "PASS"), ("fault", 0.374, "FAIL")):
        requirement = ComponentVoltageRatingRequirement(
            id="spectrum",
            reference="C1",
            expected_symbol="Device:C",
            expected_footprint="Synthetic:0603",
            expected_part_id="CAP-0603-16V",
            pins=("C1.1", "C1.2"),
            nets=("VLOAD", "GND"),
            rated_working_voltage_v=24,
            maximum_expected_voltage_v=15,
            maximum_utilization_fraction=0.8,
            rating_source="Synthetic datasheet",
            rating_conditions="Synthetic conditions",
            stress_basis="Synthetic voltage envelope",
            ripple_spectrum=CapacitorRippleSpectrum(
                bands=bands,
                allowable_loss_w=allowance,
                allowance_basis="Synthetic thermal allowance",
                spectrum_basis="Synthetic disjoint RMS bands",
                allowable_total_current_a_rms=3 if case == "control" else 2.5,
                total_current_rating_basis="Synthetic broadband current rating",
            ),
        )
        checks = component_voltage_rating_checks(
            ComponentVoltageRatingAnalysis(
                basis="Synthetic spectrum review", requirements=(requirement,)
            ),
            observed,
        )
        result = next(check for check in checks if check.id.endswith("/ripple-spectrum-loss"))
        current = next(check for check in checks if check.id.endswith("/ripple-spectrum-current"))
        expected_current = "PASS" if case == "control" else "FAIL"
        if (
            result.status != expected
            or current.status != expected_current
            or any(
                check.status != "PASS"
                for check in checks
                if check.id not in {result.id, current.id}
            )
        ):
            raise ValueError("Native ripple spectrum control did not match expected checks")
        log.event(
            f"component-voltage-rating-fixture/ripple-spectrum-{case}",
            "PASS",
            project=project,
            kicad_version=version,
            image=image,
            fixture_sha256=fixture_sha256,
            normalized_netlist_sha256=netlist_sha256,
            spectrum_status=result.status,
            spectrum_current_status=current.status,
            loss_allowance_w=allowance,
        )
