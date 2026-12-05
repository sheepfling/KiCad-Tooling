"""Native I2C pull-up requirement coverage fixture checks."""

from __future__ import annotations

from collections.abc import Mapping

from .ci_hosted_support import HostedLog
from .hwrepo.i2c_pullup_contract_coverage import i2c_pullup_contract_coverage_candidates
from .hwrepo.i2c_pullup_heuristics import i2c_pullup_heuristic_coverage
from .hwrepo.i2c_pullup_models import I2cPullupAnalysis
from .hwrepo.netlist_contract_models import NetlistContract


def i2c_pullup_contract_coverage_fixture_lane(
    *,
    project: str,
    version: str,
    image: str,
    log: HostedLog,
    requirement: I2cPullupAnalysis,
    contract_path: str,
    contract_sha256: str,
    source_hashes: Mapping[str, str],
    raw_hashes: Mapping[tuple[str, str], str],
    normalized_hashes: Mapping[tuple[str, str], str],
    observations: Mapping[tuple[str, str], NetlistContract],
    command_receipt: str,
) -> None:
    """Check missing and exact pull-up requirement coverage on native exports."""
    resistor_control = observations[("low_resistance_control", "first")]
    resistor_netlist_hash = raw_hashes[("low_resistance_control", "first")]
    missing_resistor_coverage = i2c_pullup_heuristic_coverage(
        resistor_control,
        netlist_sha256=resistor_netlist_hash,
        source_path=None,
        source_sha256=None,
        state="not_configured",
    )
    missing_resistor_findings = i2c_pullup_contract_coverage_candidates(
        resistor_control, missing_resistor_coverage
    )
    exact_bus_spec = requirement.model_copy(update={"arrays": (), "series_paths": ()})
    exact_resistor_coverage = i2c_pullup_heuristic_coverage(
        resistor_control,
        netlist_sha256=resistor_netlist_hash,
        source_path=contract_path,
        source_sha256=contract_sha256,
        state="required",
        spec=exact_bus_spec,
    )
    exact_resistor_findings = i2c_pullup_contract_coverage_candidates(
        resistor_control, exact_resistor_coverage
    )
    if len(missing_resistor_findings) != 1 or exact_resistor_findings:
        raise ValueError(
            "Native I2C pull-up did not distinguish missing from exact bus coverage: "
            f"unconfigured={missing_resistor_findings!r}, exact={exact_resistor_findings!r}"
        )
    log.event(
        "i2c-pullup-fixture/contract-coverage",
        "PASS",
        project=project,
        kicad_version=version,
        image=image,
        source_sha256=source_hashes["low_resistance_control"],
        native_netlist_sha256=resistor_netlist_hash,
        repeat_native_netlist_sha256=raw_hashes[("low_resistance_control", "repeat")],
        normalized_netlist_sha256=normalized_hashes[("low_resistance_control", "first")],
        repeat_normalized_netlist_sha256=normalized_hashes[("low_resistance_control", "repeat")],
        unconfigured_findings=",".join(item.rule_id for item in missing_resistor_findings),
        exact_bus_findings=",".join(item.rule_id for item in exact_resistor_findings) or "none",
        electrical_requirements_sha256=contract_sha256,
        command_receipt=command_receipt,
    )

    array_control = observations[("control", "first")]
    array_netlist_hash = raw_hashes[("control", "first")]
    missing_array_coverage = i2c_pullup_heuristic_coverage(
        array_control,
        netlist_sha256=array_netlist_hash,
        source_path=None,
        source_sha256=None,
        state="not_configured",
    )
    missing_array_findings = i2c_pullup_contract_coverage_candidates(
        array_control, missing_array_coverage
    )
    exact_array_coverage = i2c_pullup_heuristic_coverage(
        array_control,
        netlist_sha256=array_netlist_hash,
        source_path=contract_path,
        source_sha256=contract_sha256,
        state="required",
        spec=requirement,
    )
    exact_array_findings = i2c_pullup_contract_coverage_candidates(
        array_control, exact_array_coverage
    )
    if (
        len(missing_array_findings) != 1
        or exact_array_findings
        or not any(
            item.startswith("RN1 (Synthetic:ResistorArray; 4x4.7k")
            for item in missing_array_findings[0].evidence.get("possible_resistor_array_biases", ())
        )
        or missing_array_findings[0].evidence.get("endpoint_pins") != ("U1.1", "U1.2")
    ):
        raise ValueError(
            "Native I2C array did not distinguish missing from exact pull-up coverage: "
            f"unconfigured={missing_array_findings!r}, exact={exact_array_findings!r}"
        )
    log.event(
        "i2c-pullup-fixture/array-contract-coverage",
        "PASS",
        project=project,
        kicad_version=version,
        image=image,
        source_sha256=source_hashes["control"],
        native_netlist_sha256=array_netlist_hash,
        repeat_native_netlist_sha256=raw_hashes[("control", "repeat")],
        normalized_netlist_sha256=normalized_hashes[("control", "first")],
        repeat_normalized_netlist_sha256=normalized_hashes[("control", "repeat")],
        endpoint_pins=",".join(missing_array_findings[0].evidence["endpoint_pins"]),
        possible_resistor_array_biases=";".join(
            missing_array_findings[0].evidence["possible_resistor_array_biases"]
        ),
        resistor_array_pin_assignments=";".join(
            missing_array_findings[0].evidence["resistor_array_pin_assignments"]
        ),
        unconfigured_findings=",".join(item.rule_id for item in missing_array_findings),
        exact_array_findings=",".join(item.rule_id for item in exact_array_findings) or "none",
        electrical_requirements_path=contract_path,
        electrical_requirements_sha256=contract_sha256,
        command_receipt=command_receipt,
    )
