"""Synthetic STM32 CubeMX and KiCad pin-map comparison regressions."""

from __future__ import annotations

import hashlib
import tempfile
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint_stm32_coverage import scan_stm32_pin_maps
from kicad_tooling.hwrepo.models import DesignLintPolicy
from kicad_tooling.hwrepo.stm32_pin_map import parse_cubemx_ioc, stm32_pin_map_mismatches
from kicad_tooling.hwrepo.stm32_pin_map_models import (
    Stm32CubeMxPinMap,
    Stm32PinMapCoverageReport,
    Stm32PinRequirement,
)
from tests.stm32_pin_map_support import (
    IOC_CONFLICT_FORWARD,
    IOC_CONFLICT_REVERSED,
    IOC_ESCAPED_PIN_KEY,
    IOC_FIXTURE,
    NETLIST_SHA256,
    sample_map,
    sample_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.interface_lint]


def test_correct_netlist_and_cube_mx_values_are_a_control() -> None:
    content = IOC_FIXTURE.read_bytes()
    document = parse_cubemx_ioc(content)
    assert document.issues == ()
    mismatches = stm32_pin_map_mismatches(
        sample_map(),
        sample_netlist(),
        document,
        ioc_sha256=hashlib.sha256(content).hexdigest(),
        map_sha256="b" * 64,
        netlist_sha256=NETLIST_SHA256,
    )
    assert mismatches == ()


def test_netlist_or_cube_mx_drift_emits_mismatch() -> None:
    content = (
        IOC_FIXTURE.read_bytes()
        .replace(b"PA0.Signal=GPIO_Input", b"PA0.Signal=GPIO_Output")
        .replace(b"PA0.GPIO_Label=BUTTON", b"PA0.GPIO_Label=STATUS_LED")
    )
    document = parse_cubemx_ioc(content)
    mapped = sample_map()
    mismatches = stm32_pin_map_mismatches(
        mapped,
        sample_netlist(),
        document,
        ioc_sha256=hashlib.sha256(content).hexdigest(),
        map_sha256="b" * 64,
        netlist_sha256=NETLIST_SHA256,
    )
    assert tuple(item.port_pin for item in mismatches) == ("PA0",)
    assert any("signal is GPIO_Output" in issue for issue in mismatches[0].issues)
    assert any("GPIO label is STATUS_LED" in issue for issue in mismatches[0].issues)
    wrong_netlist = sample_netlist().model_copy(
        update={"nets": {"OTHER": ("U1.1",), "I2C_SCL": ("U1.2",), "I2C_SDA": ("U1.3",)}}
    )
    wrong_net_mismatches = stm32_pin_map_mismatches(
        mapped,
        wrong_netlist,
        parse_cubemx_ioc(IOC_FIXTURE.read_bytes()),
        ioc_sha256="c" * 64,
        map_sha256="b" * 64,
        netlist_sha256=NETLIST_SHA256,
    )
    assert any("U1.1 is on OTHER" in issue for issue in wrong_net_mismatches[0].issues)


def test_identity_dnp_and_missing_ioc_pin_faults_are_visible() -> None:
    content = (
        IOC_FIXTURE.read_bytes()
        .replace(b"PA0.GPIO_Label=BUTTON\n", b"")
        .replace(b"PA0.Signal=GPIO_Input\n", b"")
    )
    document = parse_cubemx_ioc(content)
    mismatches = stm32_pin_map_mismatches(
        sample_map(),
        sample_netlist(wrong_symbol=True, dnp=True),
        document,
        ioc_sha256=hashlib.sha256(content).hexdigest(),
        map_sha256="b" * 64,
        netlist_sha256=NETLIST_SHA256,
    )
    assert len(mismatches) == 3
    first_issues = mismatches[0].issues
    assert any("symbol is Synthetic:WrongPart" in issue for issue in first_issues)
    assert any("marked DNP" in issue for issue in first_issues)
    assert any("has no assignment for PA0" in issue for issue in first_issues)


def test_exact_aliases_and_reasoned_package_exclusions_are_accepted() -> None:
    aliased_content = (
        IOC_FIXTURE.read_bytes()
        .replace(b"PB6.Signal=I2C1_SCL", b"PB6.Signal=I2C1_SCL_ALT")
        .replace(b"PB6.GPIO_Label=SCL", b"PB6.GPIO_Label=CLOCK")
    )
    aliased_map = sample_map().model_copy(
        update={
            "pins": (
                sample_map().pins[0],
                sample_map()
                .pins[1]
                .model_copy(
                    update={
                        "accepted_ioc_signals": ("I2C1_SCL_ALT",),
                        "accepted_ioc_gpio_labels": ("CLOCK",),
                    }
                ),
                sample_map().pins[2],
            )
        }
    )
    mismatches = stm32_pin_map_mismatches(
        aliased_map,
        sample_netlist(),
        parse_cubemx_ioc(aliased_content),
        ioc_sha256=hashlib.sha256(aliased_content).hexdigest(),
        map_sha256="b" * 64,
        netlist_sha256=NETLIST_SHA256,
    )
    assert mismatches == ()
    assert aliased_map.exclusions[0].port_pin == "PA13"


def test_cubemx_alternate_function_and_escaped_pin_suffixes_are_supported() -> None:
    escaped = parse_cubemx_ioc(IOC_ESCAPED_PIN_KEY.read_bytes())
    document = parse_cubemx_ioc(
        b"PC13-ANTI_TAMP.Signal=GPIO_Output\nPA13-JTMS/SWDIO.Signal=SYS_JTMS-SWDIO\n"
    )
    assert escaped.issues == ()
    assert escaped.pins["ph0"].port_pin == "PH0"
    assert escaped.pins["ph0"].raw_key == "PH0\\ -\\ OSC_IN"
    assert document.issues == ()
    assert {pin.port_pin for pin in document.pins.values()} == {"PC13", "PA13"}


def test_package_pin_inventory_requires_exact_map_or_reasoned_exclusion() -> None:
    payload = sample_map().model_dump(mode="python")
    payload["exclusions"] = ()
    with pytest.raises(ValidationError, match="Every CubeMX package pin"):
        Stm32CubeMxPinMap.model_validate(payload, strict=True)
    with pytest.raises(ValidationError, match="Generic CubeMX GPIO signals"):
        Stm32PinRequirement(
            port_pin="PA0",
            symbol_pin="1",
            expected_net="USER_BUTTON",
            accepted_ioc_signals=("GPIO_Input",),
            accepted_ioc_gpio_labels=None,
        )


def test_duplicate_or_unsupported_ioc_assignments_block_coverage() -> None:
    duplicate = parse_cubemx_ioc(b"PB6.Signal=I2C1_SCL\nPB6.Signal=I2C1_SDA\n")
    assert any("duplicate CubeMX Signal" in issue for issue in duplicate.issues)
    unsupported = parse_cubemx_ioc(b"PBA.Bad.Signal=UART1_TX\n")
    assert any("unsupported CubeMX pin key" in issue for issue in unsupported.issues)
    with tempfile.TemporaryDirectory(prefix="stm32-ioc-blocked-") as temporary:
        root = Path(temporary)
        source = root / "firmware/controller.ioc"
        source.parent.mkdir()
        source.write_bytes(b"PB6.Signal=I2C1_SCL\nPB6.Signal=I2C1_SDA\n")
        report = scan_stm32_pin_maps(
            root,
            DesignLintPolicy(stm32_pin_maps=(sample_map("firmware/controller.ioc"),)),
            sample_netlist(),
            NETLIST_SHA256,
        )
    assert report.status == "BLOCKED"
    assert "duplicate CubeMX Signal" in (report.issue or "")


@pytest.mark.parametrize(
    "fixture",
    (
        IOC_CONFLICT_FORWARD,
        IOC_CONFLICT_REVERSED,
    ),
    ids=("jtag-first", "swd-first"),
)
def test_conflicting_alternate_function_suffixes_block_coverage(fixture: Path) -> None:
    candidate = fixture.read_bytes()
    document = parse_cubemx_ioc(candidate)
    assert len(document.issues) == 1
    assert "both identify PA13" in document.issues[0]
    with tempfile.TemporaryDirectory(prefix="stm32-ioc-collision-") as temporary:
        root = Path(temporary)
        source = root / "firmware/controller.ioc"
        source.parent.mkdir()
        source.write_bytes(candidate)
        report = scan_stm32_pin_maps(
            root,
            DesignLintPolicy(stm32_pin_maps=(sample_map("firmware/controller.ioc"),)),
            sample_netlist(),
            NETLIST_SHA256,
        )
    assert report.status == "BLOCKED"
    assert "both identify PA13" in (report.issue or "")


def test_ioc_pin_assignment_order_preserves_coverage_and_source_binding() -> None:
    lines = IOC_FIXTURE.read_bytes().splitlines()
    reordered = b"\n".join((lines[0], *reversed(lines[1:]))) + b"\n"
    pin_map = sample_map("firmware/controller.ioc")
    policy = DesignLintPolicy(stm32_pin_maps=(pin_map,))

    def scan(content: bytes) -> Stm32PinMapCoverageReport:
        with tempfile.TemporaryDirectory(prefix="stm32-ioc-order-") as temporary:
            root = Path(temporary)
            source = root / "firmware/controller.ioc"
            source.parent.mkdir()
            source.write_bytes(content)
            return scan_stm32_pin_maps(root, policy, sample_netlist(), NETLIST_SHA256)

    original_report = scan(IOC_FIXTURE.read_bytes())
    reordered_report = scan(reordered)
    assert original_report.status == "COMPLETE"
    assert reordered_report.status == "COMPLETE"
    assert original_report.mismatches == reordered_report.mismatches
    assert original_report.unmapped_devices == reordered_report.unmapped_devices
    assert original_report.mapped_pin_count == reordered_report.mapped_pin_count
    assert original_report.excluded_pin_count == reordered_report.excluded_pin_count
    assert (
        original_report.ioc_source_hashes["firmware/controller.ioc"]
        != reordered_report.ioc_source_hashes["firmware/controller.ioc"]
    )
