"""Interfaces report cases for deterministic synthetic verification."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from pydantic import TypeAdapter

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_peer_candidates import DigitalPeerVoltageLintContext
from kicad_tooling.hwrepo.design_lint_peer_evaluation import PeerDesignLintScanInputs
from kicad_tooling.hwrepo.design_lint_stm32_coverage import scan_stm32_pin_maps
from kicad_tooling.hwrepo.electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
)
from kicad_tooling.hwrepo.i2c_pullup_contract import i2c_pullup_checks
from kicad_tooling.hwrepo.i2c_pullup_heuristics import i2c_pullup_heuristic_coverage
from kicad_tooling.hwrepo.models import (
    DesignLintPolicy,
)
from kicad_tooling.hwrepo.rs485_heuristics import rs485_checks
from kicad_tooling.hwrepo.serial_heuristics import serial_peer_checks
from kicad_tooling.hwrepo.serial_participants import SerialPeerRosterContext
from tests.can_peer_reference_support import can_peer_reference_netlist
from tests.design_lint_evaluation_support import empty_design_lint_evaluation_request
from tests.design_lint_fixtures import (
    can_peer_netlist,
    coach,
    header_only_spi_uart_netlist,
    serial_peer_voltage_map,
    serial_peer_voltage_netlist,
    spi_peer_voltage_map,
    spi_peer_voltage_netlist,
)
from tests.design_lint_fixtures.i2c_addresses import (
    address_map,
    address_netlist,
    responder,
)
from tests.design_lint_fixtures.i2c_addresses import (
    coach as i2c_address_coach,
)
from tests.design_lint_fixtures.i2c_arrays import array_netlist, array_requirement
from tests.electrical_serial_support import serial_peer_netlist, serial_peer_requirement
from tests.external_protection_support import (
    observed_netlist as external_protection_netlist,
)
from tests.external_protection_support import (
    protection_lint_report,
    protection_map,
)
from tests.hashseed_probe_cases.usb_interfaces import report_cases as usb_report_cases
from tests.i2c_peer_reference_support import i2c_peer_netlist
from tests.json_types import JsonObject
from tests.rs485_peer_reference_support import rs485_peer_reference_fixture
from tests.serial_participant_support import (
    alternate_function_serial_netlist,
    alternate_function_serial_peer_analysis,
)
from tests.serial_peer_reference_multichannel_support import (
    three_uart_connector_reference_netlist,
)
from tests.serial_peer_reference_support import (
    labelled_serial_reference_netlist,
)
from tests.spi_peer_reference_support import spi_peer_netlist
from tests.stm32_pin_map_support import IOC_FIXTURE
from tests.stm32_pin_map_support import sample_map as stm32_sample_map
from tests.stm32_pin_map_support import sample_netlist as stm32_sample_netlist


def serial_reference_lint_report(*, common_references: bool) -> JsonObject:
    observed = three_uart_connector_reference_netlist(common_references=common_references)
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        "synthetic-multi-uart-common-reference"
        if common_references
        else "synthetic-multi-uart-split-reference",
        coach(observed, netlist_sha256),
        DesignLintPolicy(),
    )
    return report.model_dump(mode="json")


def serial_bonded_reference_checks(*, fault: bool) -> list[JsonObject]:
    """Serialize mapped UART bond checks for hash-seed stability."""
    spec = serial_peer_requirement(reference_policy="bonded")
    observed = serial_peer_netlist(spec, fault="bond-wrong-net" if fault else None)
    return [item.model_dump(mode="json") for item in serial_peer_checks(spec, observed)]


def can_peer_lint_report(*, divergent_peer: bool) -> JsonObject:
    observed = can_peer_netlist(divergent_peer=divergent_peer)
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        "synthetic-can-peer-split" if divergent_peer else "synthetic-can-peer-common",
        coach(observed, netlist_sha256),
        DesignLintPolicy(),
    )
    return report.model_dump(mode="json")


def i2c_array_lint_report(*, wrong_sda_channel: bool) -> JsonObject:
    """Serialize an I2C array channel fault or control with authored coverage."""
    observed = array_netlist(wrong_sda_net=wrong_sda_channel)
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    requirement = array_requirement()
    requirement_sha256 = hashlib.sha256(requirement.model_dump_json().encode("utf-8")).hexdigest()
    coverage = i2c_pullup_heuristic_coverage(
        observed,
        netlist_sha256=netlist_sha256,
        source_path="projects/synthetic-i2c-array/tests/electrical.json",
        source_sha256=requirement_sha256,
        state="required",
        spec=requirement,
    )
    project_id = (
        "synthetic-i2c-array-channel-fault"
        if wrong_sda_channel
        else "synthetic-i2c-array-channel-control"
    )
    request = empty_design_lint_evaluation_request(
        project_id, coach(observed, netlist_sha256), DesignLintPolicy()
    )
    report = evaluate_request(
        replace(
            request,
            i2c_pullup_heuristic_coverage=coverage,
            electrical_contract_source_identity=ElectricalContractSourceIdentity(
                path="projects/synthetic-i2c-array/tests/electrical.json",
                sha256=requirement_sha256,
            ),
        ),
    )
    return report.model_dump(mode="json")


def i2c_array_contract_checks(*, wrong_sda_channel: bool) -> JsonObject:
    """Serialize typed checks for the I2C array fault/control pair."""
    observed = array_netlist(wrong_sda_net=wrong_sda_channel)
    requirement = array_requirement()
    return {
        "netlist_sha256": hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest(),
        "requirement_sha256": hashlib.sha256(
            requirement.model_dump_json().encode("utf-8")
        ).hexdigest(),
        "checks": [
            item.model_dump(mode="json") for item in i2c_pullup_checks(requirement, observed)
        ],
    }


def i2c_address_map_lint_report(*, strap_fault: bool) -> JsonObject:
    """Serialize a source-bound address mismatch and same-segment collision pair."""
    specification = address_map(
        responder("U1", address=0x50),
        responder("U2", address=0x51, strap=False),
    )
    observed = address_netlist(specification, strap_values={"U1": int(strap_fault)})
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    requirement_sha256 = hashlib.sha256(specification.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        "synthetic-i2c-address-map-fault" if strap_fault else "synthetic-i2c-address-map-control",
        i2c_address_coach(observed, netlist_sha256),
        DesignLintPolicy(i2c_address_map=specification),
    )
    return {
        "requirement_sha256": requirement_sha256,
        "report": report.model_dump(mode="json"),
    }


def i2c_peer_reference_lint_report(*, split_references: bool) -> JsonObject:
    """Serialize an I2C peer-reference split and common-reference control."""
    reference_nets = (
        {"U1": "GND_A", "U2": "GND_B"} if split_references else {"U1": "GND", "U2": "GND"}
    )
    observed = i2c_peer_netlist(reference_nets=reference_nets)
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        "synthetic-i2c-peer-split-reference"
        if split_references
        else "synthetic-i2c-peer-common-reference",
        coach(observed, netlist_sha256),
        DesignLintPolicy(),
    )
    return report.model_dump(mode="json")


def spi_peer_reference_lint_report(*, split_references: bool) -> JsonObject:
    """Serialize an SPI shared-clock split and common-reference control."""
    references = {"U1": "GND_A", "U2": "GND_B"} if split_references else {"U1": "GND", "U2": "GND"}
    observed = spi_peer_netlist(reference_nets=references)
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        "synthetic-spi-peer-split-reference"
        if split_references
        else "synthetic-spi-peer-common-reference",
        coach(observed, netlist_sha256),
        DesignLintPolicy(),
    )
    return report.model_dump(mode="json")


def can_peer_reference_lint_report(*, split_references: bool) -> JsonObject:
    """Serialize a CAN line-pair split and common-reference control."""
    references = {"U1": "GND_A", "U2": "GND_B"} if split_references else {"U1": "GND", "U2": "GND"}
    observed = can_peer_reference_netlist(reference_nets=references)
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        "synthetic-can-peer-split-reference"
        if split_references
        else "synthetic-can-peer-common-reference",
        coach(observed, netlist_sha256),
        DesignLintPolicy(),
    )
    return report.model_dump(mode="json")


def rs485_peer_reference_lint_report(*, split_references: bool) -> JsonObject:
    """Serialize an authored RS-485 split-reference fault and common control."""
    reference_nets = (
        {"U1": "GND_A", "U2": "GND_B", "U3": "GND_A"}
        if split_references
        else {"U1": "GND_A", "U2": "GND_A", "U3": "GND_A"}
    )
    _analysis, context, observed = rs485_peer_reference_fixture(reference_nets=reference_nets)
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    project_id = (
        "synthetic-rs485-peer-split-reference"
        if split_references
        else "synthetic-rs485-peer-common-reference"
    )
    request = empty_design_lint_evaluation_request(
        project_id, coach(observed, netlist_sha256), DesignLintPolicy()
    )
    report = evaluate_request(
        replace(
            request,
            peer_scan_inputs=PeerDesignLintScanInputs(rs485_peer_reference_context=context),
            electrical_contract_source_identity=ElectricalContractSourceIdentity(
                path="contracts/electrical.json",
                sha256="a" * 64,
            ),
        ),
    )
    return report.model_dump(mode="json")


def rs485_peer_reference_source_drift() -> JsonObject:
    """Serialize source drift against one unchanged RS-485 map and its exact checks."""
    analysis, context, source = rs485_peer_reference_fixture()
    nets = dict(source.nets)
    nets["GND_A"] = tuple(pin for pin in nets["GND_A"] if pin != "U2.5")
    nets["GND_B"] = ("U2.5",)
    observed = source.model_copy(update={"nets": nets})
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    request = empty_design_lint_evaluation_request(
        "synthetic-rs485-reference-source-drift",
        coach(observed, netlist_sha256),
        DesignLintPolicy(),
    )
    report = evaluate_request(
        replace(
            request,
            peer_scan_inputs=PeerDesignLintScanInputs(rs485_peer_reference_context=context),
            electrical_contract_source_identity=ElectricalContractSourceIdentity(
                path="contracts/electrical.json",
                sha256="a" * 64,
            ),
        ),
    )
    return {
        "report": report.model_dump(mode="json"),
        "checks": [item.model_dump(mode="json") for item in rs485_checks(analysis, observed)],
    }


def external_protection_lint_report(*, fault: bool) -> JsonObject:
    """Serialize a mapped protector net fault and its repaired control."""
    requirement = protection_map()
    observed = external_protection_netlist(fault="protector-wrong-net" if fault else None)
    netlist_sha256, report = protection_lint_report(requirement, observed)
    return {
        "requirement_sha256": hashlib.sha256(
            requirement.model_dump_json().encode("utf-8")
        ).hexdigest(),
        "report": report.model_dump(mode="json"),
        "netlist_sha256": netlist_sha256,
    }


def spi_peer_voltage_lint_report(*, mapped: bool) -> JsonObject:
    observed = spi_peer_voltage_netlist()
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    analysis = spi_peer_voltage_map((("U1.1", "U2.1"), ("U1.2", "U2.2"))) if mapped else None
    source_sha256 = (
        None
        if analysis is None
        else hashlib.sha256(analysis.model_dump_json().encode("utf-8")).hexdigest()
    )
    source_path = "projects/synthetic-spi-peer-voltage/tests/electrical.json"
    context = DigitalPeerVoltageLintContext(
        state="required" if analysis is not None else "not_configured",
        analysis=analysis,
        source_identity=(
            ElectricalContractSourceIdentity(path=source_path, sha256=source_sha256)
            if source_sha256 is not None
            else None
        ),
    )
    project_id = (
        "synthetic-spi-peer-voltage-map-control"
        if mapped
        else "synthetic-spi-peer-voltage-unmapped-review"
    )
    request = empty_design_lint_evaluation_request(
        project_id, coach(observed, netlist_sha256), DesignLintPolicy()
    )
    report = evaluate_request(
        replace(
            request,
            peer_scan_inputs=PeerDesignLintScanInputs(digital_peer_voltage_context=context),
            electrical_contract_source_identity=(
                None
                if source_sha256 is None
                else ElectricalContractSourceIdentity(path=source_path, sha256=source_sha256)
            ),
        ),
    )
    return report.model_dump(mode="json")


def serial_peer_voltage_lint_report(*, mapped: bool) -> JsonObject:
    observed = serial_peer_voltage_netlist()
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    analysis = serial_peer_voltage_map() if mapped else None
    source_sha256 = (
        None
        if analysis is None
        else hashlib.sha256(analysis.model_dump_json().encode("utf-8")).hexdigest()
    )
    source_path = "projects/synthetic-serial-peer-voltage/tests/electrical.json"
    context = DigitalPeerVoltageLintContext(
        state="required" if analysis is not None else "not_configured",
        analysis=analysis,
        source_identity=(
            ElectricalContractSourceIdentity(path=source_path, sha256=source_sha256)
            if source_sha256 is not None
            else None
        ),
    )
    project_id = (
        "synthetic-uart-peer-voltage-map-control"
        if mapped
        else "synthetic-uart-peer-voltage-unmapped-review"
    )
    request = empty_design_lint_evaluation_request(
        project_id, coach(observed, netlist_sha256), DesignLintPolicy()
    )
    report = evaluate_request(
        replace(
            request,
            peer_scan_inputs=PeerDesignLintScanInputs(digital_peer_voltage_context=context),
            electrical_contract_source_identity=(
                None
                if source_sha256 is None
                else ElectricalContractSourceIdentity(path=source_path, sha256=source_sha256)
            ),
        ),
    )
    return report.model_dump(mode="json")


def stm32_pin_map_lint_report(*, mismatch: bool) -> JsonObject:
    with TemporaryDirectory(prefix="stm32-hash-seed-") as temporary:
        root = Path(temporary)
        source = root / "firmware/controller.ioc"
        source.parent.mkdir(parents=True)
        content = IOC_FIXTURE.read_bytes()
        if mismatch:
            content = content.replace(b"PB6.Signal=I2C1_SCL", b"PB6.Signal=I2C1_SDA", 1)
        source.write_bytes(content)
        observed = stm32_sample_netlist()
        netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
        policy = DesignLintPolicy(stm32_pin_maps=(stm32_sample_map("firmware/controller.ioc"),))
        coverage = scan_stm32_pin_maps(root, policy, observed, netlist_sha256)
        request = replace(
            empty_design_lint_evaluation_request(
                "synthetic-stm32-map", coach(observed, netlist_sha256), policy
            ),
            stm32_pin_map_coverage=coverage,
            current_stm32_ioc_source_hashes=coverage.ioc_source_hashes,
        )
        report = evaluate_request(request)
        return report.model_dump(mode="json")


def header_only_spi_uart_lint_report() -> JsonObject:
    observed = header_only_spi_uart_netlist()
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    report = evaluate(
        "synthetic-external-bus-headers", coach(observed, netlist_sha256), DesignLintPolicy()
    )
    return report.model_dump(mode="json")


def serial_label_lint_report(*, mapped: bool) -> JsonObject:
    observed = alternate_function_serial_netlist()
    netlist_sha256 = hashlib.sha256(observed.model_dump_json().encode("utf-8")).hexdigest()
    source_identity: ElectricalContractSourceIdentity | None = None
    if mapped:
        analysis = alternate_function_serial_peer_analysis()
        map_sha256 = hashlib.sha256(analysis.model_dump_json().encode("utf-8")).hexdigest()
        source_identity = ElectricalContractSourceIdentity(
            path="projects/synthetic-serial-label/tests/electrical.json",
            sha256=map_sha256,
        )
        context = SerialPeerRosterContext(
            state="required",
            analysis=analysis,
            source_identity=source_identity,
        )
    else:
        context = SerialPeerRosterContext(state="not_configured")
    project_id = "synthetic-serial-label-mapped" if mapped else "synthetic-serial-label-unmapped"
    request = empty_design_lint_evaluation_request(
        project_id, coach(observed, netlist_sha256), DesignLintPolicy()
    )
    report = evaluate_request(
        replace(
            request,
            peer_scan_inputs=PeerDesignLintScanInputs(serial_peer_roster=context),
            electrical_contract_source_identity=source_identity,
        )
    )
    return report.model_dump(mode="json")


def report_cases() -> JsonObject:
    return TypeAdapter(JsonObject).validate_python(
        {
            **usb_report_cases(),
            "i2c_array_fault": i2c_array_lint_report(wrong_sda_channel=True),
            "i2c_array_control": i2c_array_lint_report(wrong_sda_channel=False),
            "i2c_array_contract_fault": i2c_array_contract_checks(wrong_sda_channel=True),
            "i2c_array_contract_control": i2c_array_contract_checks(wrong_sda_channel=False),
            "i2c_address_map_fault": i2c_address_map_lint_report(strap_fault=True),
            "i2c_address_map_control": i2c_address_map_lint_report(strap_fault=False),
            "i2c_peer_reference_fault": i2c_peer_reference_lint_report(split_references=True),
            "i2c_peer_reference_control": i2c_peer_reference_lint_report(split_references=False),
            "spi_peer_reference_fault": spi_peer_reference_lint_report(split_references=True),
            "spi_peer_reference_control": spi_peer_reference_lint_report(split_references=False),
            "can_peer_reference_fault": can_peer_reference_lint_report(split_references=True),
            "can_peer_reference_control": can_peer_reference_lint_report(split_references=False),
            "rs485_peer_reference_fault": rs485_peer_reference_lint_report(split_references=True),
            "rs485_peer_reference_control": rs485_peer_reference_lint_report(
                split_references=False
            ),
            "rs485_peer_reference_source_drift": rs485_peer_reference_source_drift(),
            "external_protection_fault": external_protection_lint_report(fault=True),
            "external_protection_control": external_protection_lint_report(fault=False),
            "serial_label_unmapped": serial_label_lint_report(mapped=False),
            "serial_label_mapped_control": serial_label_lint_report(mapped=True),
            "serial_reference_fault": serial_reference_lint_report(common_references=False),
            "serial_reference_control": serial_reference_lint_report(common_references=True),
            "spi_peer_voltage_unmapped": spi_peer_voltage_lint_report(mapped=False),
            "spi_peer_voltage_mapped_control": spi_peer_voltage_lint_report(mapped=True),
            "serial_peer_voltage_unmapped": serial_peer_voltage_lint_report(mapped=False),
            "serial_peer_voltage_mapped_control": serial_peer_voltage_lint_report(mapped=True),
            "can_peer_fault": can_peer_lint_report(divergent_peer=True),
            "can_peer_control": can_peer_lint_report(divergent_peer=False),
            "serial_reference_bond_fault": serial_bonded_reference_checks(fault=True),
            "serial_reference_bond_control": serial_bonded_reference_checks(fault=False),
            "header_only_spi_uart_boundary": header_only_spi_uart_lint_report(),
            "serial_label_reference_fault": evaluate(
                "synthetic-uart-label-reference-fault",
                coach(labelled_serial_reference_netlist()),
                DesignLintPolicy(),
            ).model_dump(mode="json"),
            "serial_label_reference_control": evaluate(
                "synthetic-uart-label-reference-control",
                coach(
                    labelled_serial_reference_netlist(
                        first_reference_net="GND", second_reference_net="GND"
                    )
                ),
                DesignLintPolicy(),
            ).model_dump(mode="json"),
            "stm32_pin_map_fault": stm32_pin_map_lint_report(mismatch=True),
            "stm32_pin_map_control": stm32_pin_map_lint_report(mismatch=False),
        }
    )
