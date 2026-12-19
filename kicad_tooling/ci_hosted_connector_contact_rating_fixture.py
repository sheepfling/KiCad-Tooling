"""Validate native contact rating fixture evidence and controls."""

from __future__ import annotations

import hashlib
import json

from .ci_hosted_component_rating_context import ComponentRatingFixtureContext
from .ci_hosted_connector_group_fixture import connector_group_fixture_status
from .ci_hosted_support import HostedLog
from .hwrepo.connector_contact_loss import ConnectorContactLossLimit
from .hwrepo.connector_contact_pulse import ConnectorContactPulseLimit
from .hwrepo.connector_contact_pulse_loss import ConnectorPulseLossLimit
from .hwrepo.connector_contact_rating_models import (
    ConnectorContactCurrentRequirement,
    ConnectorContactRatingAnalysis,
    ConnectorContactRatingRequirement,
)
from .hwrepo.connector_contact_ratings import connector_contact_rating_checks
from .hwrepo.connector_contact_repetition import ConnectorContactRepetitionLimit
from .hwrepo.connector_contact_thermal import ConnectorContactThermalLimit
from .hwrepo.connector_contact_voltage import ConnectorContactVoltageLimit
from .hwrepo.connector_loaded_contact_models import (
    ConnectorLoadedContactLimit,
    ConnectorLoadedContactPopulation,
)
from .hwrepo.contracts import read_kicad_erc_report
from .hwrepo.evidence import digest
from .hwrepo.native_report_parsing import read_netlist
from .hwrepo.netlist_contract_models import NetlistContract


def verify_connector_contact_rating_fixture(
    context: ComponentRatingFixtureContext, log: HostedLog
) -> None:
    root = context.root
    project = context.project
    config = context.config
    pinned = context.pinned
    contact_fixture = context.contact_fixture
    contact_fixture_sha256 = context.contact_fixture_sha256
    scratch = context.scratch
    output = context.output
    contact_parsed: dict[str, NetlistContract] = {}
    contact_normalized_hashes: dict[str, str] = {}
    contact_erc_hashes: dict[str, str] = {}
    contact_erc_types: dict[str, tuple[tuple[str, str], ...]] = {}
    for run in ("first", "repeat"):
        netlist_path = output / f"contact.{run}.netlist.xml"
        erc_path = output / f"contact.{run}.erc.json"
        if not netlist_path.is_file() or not erc_path.is_file():
            raise ValueError(
                "Native connector contact-rating fixture omitted a repeated export or ERC"
            )
        observed_contact = read_netlist(netlist_path)
        normalized = json.dumps(
            observed_contact.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        contact_normalized_hashes[run] = hashlib.sha256(normalized).hexdigest()
        contact_parsed[run] = observed_contact
        erc_report = read_kicad_erc_report(erc_path)
        if erc_report.kicad_version != config.kicad_version:
            raise ValueError(
                "Native connector contact-rating ERC version differs from its pinned KiCad version"
            )
        contact_erc_types[run] = tuple(
            sorted((item.type, item.severity) for item in erc_report.violations)
        )
        errors = tuple(item for item in contact_erc_types[run] if item[1] == "error")
        if errors:
            raise ValueError(f"Synthetic contact-rating schematic has native ERC errors: {errors}")
        contact_erc_hashes[run] = hashlib.sha256(
            json.dumps(contact_erc_types[run], separators=(",", ":"), ensure_ascii=False).encode(
                "utf-8"
            )
        ).hexdigest()
    if contact_normalized_hashes["first"] != contact_normalized_hashes["repeat"]:
        raise ValueError("Native connector contact-rating exports differ after normalization")
    if contact_erc_hashes["first"] != contact_erc_hashes["repeat"]:
        raise ValueError("Native connector contact-rating ERC results differ after normalization")

    contact_observed = contact_parsed["first"]

    def contact_check(
        maximum_expected_current_a: float,
        maximum_expected_voltage_v: float = 1.6,
        reference_function: str | None = None,
        pulse_i2t: float = 0.16,
        rms_allowance: float = 2.0,
        pulse_energy: float = 0.016,
        temperature_limit: float = 60,
        thermal_ambient: float = 40,
        external_heat: float = 0,
    ) -> tuple[str, str, str, str, str, str, str, str]:
        contact = ConnectorContactCurrentRequirement(
            id="contact-current",
            pin_number="1",
            expected_function="Pin_1",
            expected_net="CONTACT_CURRENT",
            rated_current_a=3.0,
            derated_allowable_current_a=2.0,
            maximum_expected_current_a=maximum_expected_current_a,
            maximum_utilization_fraction=0.8,
            rating_source="Synthetic connector specification, contact-current table",
            rating_conditions="Synthetic 20 C ambient, two loaded contacts, stated wire gauge",
            derating_basis="Synthetic project review for the stated test conditions",
            load_basis="Synthetic maximum DC load assigned to this individual contact",
            thermal_limit=ConnectorContactThermalLimit(
                maximum_ambient_c=thermal_ambient,
                maximum_contact_temperature_c=temperature_limit,
                thermal_resistance_c_per_w=50,
                maximum_external_heat_w=external_heat,
                external_heat_basis="Synthetic reviewed external heat",
                basis="Synthetic installed contact thermal model",
            ),
            pulse_loss_limit=ConnectorPulseLossLimit(
                maximum_resistance_ohms=0.1,
                maximum_drop_v=0.4,
                maximum_energy_j=pulse_energy,
                basis="Synthetic transient resistance and loss limits",
            ),
            repetition_limit=ConnectorContactRepetitionLimit(
                minimum_period_s=0.04,
                rated_minimum_period_s=0.02,
                maximum_idle_current_a=0,
                allowable_rms_current_a=rms_allowance,
                basis="Synthetic reviewed rectangular pulse train",
            ),
            pulse_limit=ConnectorContactPulseLimit(
                maximum_pulse_current_a=4,
                maximum_pulse_duration_s=0.01,
                allowable_pulse_current_a=4,
                rated_pulse_duration_s=0.01,
                allowable_i2t_a2s=pulse_i2t,
                basis="Synthetic rectangular pulse rating",
            ),
            loss_limit=ConnectorContactLossLimit(
                maximum_resistance_ohms=0.1,
                maximum_drop_v=0.16,
                maximum_power_w=0.256,
                basis="Synthetic end-of-life resistance and loss allowances",
            ),
            voltage_limit=ConnectorContactVoltageLimit(
                reference_pin_number="2",
                expected_reference_net="GND",
                expected_reference_function=reference_function,
                rated_voltage_v=3.0,
                allowable_voltage_v=2.0,
                maximum_expected_voltage_v=maximum_expected_voltage_v,
                maximum_utilization_fraction=0.8,
                rating_basis="Synthetic contact voltage rating",
                conditions="Synthetic DC conditions",
                load_basis="Synthetic maximum contact-to-return voltage",
            ),
        )
        requirement = ConnectorContactRatingRequirement(
            id="host-connector",
            reference="J1",
            expected_symbol="Connector_Generic:Conn_01x02",
            expected_footprint="Synthetic:Header_1x02",
            expected_part_id="SYNTHETIC-HEADER-2P-3A",
            native_pin_numbers=("1", "2"),
            contacts=(contact,),
            loaded_contact_populations=(
                ConnectorLoadedContactPopulation(
                    id="operating",
                    contact_ids=("contact-current",),
                    minimum_ambient_c=0,
                    maximum_ambient_c=40,
                    population_basis="Synthetic single loaded contact",
                    limits=(
                        ConnectorLoadedContactLimit(
                            minimum_loaded_contacts=1,
                            maximum_loaded_contacts=1,
                            minimum_ambient_c=0,
                            maximum_ambient_c=40,
                            allowable_current_per_contact_a=2,
                            basis="Synthetic contact rating",
                        ),
                    ),
                ),
            ),
        )
        spec = ConnectorContactRatingAnalysis(
            basis="Synthetic per-contact connector current comparison",
            requirements=(requirement,),
        )
        checks = connector_contact_rating_checks(spec, contact_observed)
        margins = {
            item.id.rsplit("/", 1)[-1]: item.status
            for item in checks
            if item.id.rsplit("/", 1)[-1]
            in {
                "utilization",
                "voltage",
                "resistive-loss",
                "i2t",
                "rms",
                "energy",
                "temperature",
                "thermal-ambient-coverage",
            }
        }
        unexpected = tuple(
            item.id
            for item in checks
            if item.id.rsplit("/", 1)[-1]
            not in {
                "utilization",
                "voltage",
                "resistive-loss",
                "i2t",
                "rms",
                "energy",
                "temperature",
                "thermal-ambient-coverage",
            }
            and item.status != "PASS"
        )
        if unexpected:
            raise ValueError(f"Native contact identity and pin map did not pass: {unexpected}")
        return (
            margins["utilization"],
            margins["voltage"],
            margins["resistive-loss"],
            margins["i2t"],
            margins["rms"],
            margins["energy"],
            margins["temperature"],
            margins["thermal-ambient-coverage"],
        )

    (
        contact_control_status,
        voltage_control,
        loss_control,
        pulse_control,
        rms_control,
        energy_control,
        thermal_control,
        ambient_control,
    ) = contact_check(1.6)
    fault = contact_check(1.61)
    contact_fault_status, voltage_current_fault, loss_fault = fault[:3]
    voltage_case = contact_check(1.6, 1.61)
    voltage_current_control, voltage_fault = voltage_case[:2]
    reference_function_control = contact_check(1.6, reference_function="Pin_2")[1]
    reference_function_fault = contact_check(1.6, reference_function="Wrong_Return")[1]
    if (reference_function_control, reference_function_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector reference function fault was not distinguished")
    if (contact_control_status, voltage_control) != ("PASS", "PASS"):
        raise ValueError("Native connector contact-rating equality control did not pass")
    if (contact_fault_status, voltage_current_fault) != ("FAIL", "PASS"):
        raise ValueError("Native connector contact over-utilization fault was not detected")
    if (voltage_current_control, voltage_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector contact over-voltage fault was not detected")
    _, _, _, pulse_fault, _, _, _, _ = contact_check(1.6, pulse_i2t=0.15)
    rms_fault = contact_check(1.6, rms_allowance=1.99)[4]
    energy_fault = contact_check(1.6, pulse_energy=0.015)[5]
    thermal_fault = contact_check(1.6, temperature_limit=52.79)[6]
    ambient_fault = contact_check(1.6, thermal_ambient=39)[7]
    if (ambient_control, ambient_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector thermal ambient coverage fault was not detected")
    train_thermal_fault = contact_check(1.6, temperature_limit=55)[6]
    if (thermal_control, train_thermal_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector pulse-train thermal fault was not detected")
    external_heat_fault = contact_check(1.6, external_heat=1)[6]
    if (thermal_control, external_heat_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector external heat fault was not detected")
    if (thermal_control, thermal_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector temperature fault was not detected")
    if (energy_control, energy_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector pulse energy fault was not detected")
    if (rms_control, rms_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector pulse train RMS fault was not detected")
    if (pulse_control, pulse_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector pulse I²t fault was not detected")
    if (loss_control, loss_fault) != ("PASS", "FAIL"):
        raise ValueError("Native connector contact resistive loss fault was not detected")
    group_control = connector_group_fixture_status(contact_observed, 0.8)
    group_fault = connector_group_fixture_status(contact_observed, 0.81)
    if group_control != "PASS" or group_fault != "FAIL":
        raise ValueError(
            "Native connector aggregate current controls did not distinguish the fault"
        )

    contact_receipt = (scratch / "native.command.json").relative_to(root).as_posix()
    log.event(
        "connector-contact-rating-fixture/native-export",
        "PASS",
        project=project,
        kicad_version=config.kicad_version,
        image=pinned,
        fixture_sha256=contact_fixture_sha256,
        first_netlist_sha256=digest(output / "contact.first.netlist.xml"),
        repeat_netlist_sha256=digest(output / "contact.repeat.netlist.xml"),
        normalized_netlist_sha256=contact_normalized_hashes["first"],
        repeat_normalized_netlist_sha256=contact_normalized_hashes["repeat"],
        normalized_erc_sha256=contact_erc_hashes["first"],
        repeat_normalized_erc_sha256=contact_erc_hashes["repeat"],
        native_erc_types=";".join(
            f"{kind}:{severity}" for kind, severity in contact_erc_types["first"]
        )
        or "none",
        native_erc_error_types="none",
        repeatable="true",
        repeatability_basis="normalized_netlist_and_erc_types",
        command_receipt=contact_receipt,
    )
    for case, maximum_current_a, status in (
        ("control", 1.6, contact_control_status),
        ("over-limit-fault", 1.61, contact_fault_status),
    ):
        log.event(
            f"connector-contact-rating-fixture/{case}",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned,
            fixture_sha256=contact_fixture_sha256,
            normalized_netlist_sha256=contact_normalized_hashes["first"],
            normalized_erc_sha256=contact_erc_hashes["first"],
            native_erc_error_types="none",
            maximum_expected_current_a=maximum_current_a,
            utilization_status=status,
            voltage_status=voltage_control if case == "control" else voltage_current_fault,
            voltage_fault_status=voltage_fault,
            ambient_control_status=ambient_control,
            ambient_fault_status=ambient_fault,
            train_thermal_fault_status=train_thermal_fault,
            external_heat_fault_status=external_heat_fault,
            thermal_control_status=thermal_control,
            thermal_fault_status=thermal_fault,
            energy_control_status=energy_control,
            energy_fault_status=energy_fault,
            rms_control_status=rms_control,
            rms_fault_status=rms_fault,
            pulse_control_status=pulse_control,
            pulse_fault_status=pulse_fault,
            loss_control_status=loss_control,
            loss_fault_status=loss_fault,
            reference_function_control_status=reference_function_control,
            reference_function_fault_status=reference_function_fault,
            repeatable="true",
        )
    for case, status in (("group-control", group_control), ("group-over-limit-fault", group_fault)):
        log.event(
            f"connector-contact-rating-fixture/{case}",
            "PASS",
            project=project,
            kicad_version=config.kicad_version,
            image=pinned,
            fixture_sha256=contact_fixture_sha256,
            normalized_netlist_sha256=contact_normalized_hashes["first"],
            normalized_erc_sha256=contact_erc_hashes["first"],
            native_erc_error_types="none",
            utilization_status=status,
            repeatable="true",
        )
    if digest(contact_fixture) != contact_fixture_sha256:
        raise ValueError("Synthetic connector contact-rating fixture changed during native export")
