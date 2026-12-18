"""Native KiCad evidence for reviewed connector power separation."""

import os
from pathlib import Path

import pytest

from kicad_tooling.ci_hosted_connector_return_context import (
    prepare_connector_return_fixture_context,
)
from kicad_tooling.ci_hosted_support import HostedLog
from kicad_tooling.hwrepo.connector_coverage import evaluate
from kicad_tooling.hwrepo.connector_peer_pin_models import ConnectorPinRole
from kicad_tooling.hwrepo.interface_catalog_models import InterfacePin, InterfaceRecord
from kicad_tooling.hwrepo.models import ConnectorInterfaceReview, DesignLintPolicy
from tests.synthetic_design_lint_project import (
    PINNED_NATIVE_KICAD_IMAGES,
    synthetic_design_lint_project,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.native_kicad,
    pytest.mark.slow,
    pytest.mark.skipif(
        os.environ.get("KICAD_RUN_NATIVE_CONNECTOR_FIXTURES") != "1",
        reason="native connector fixtures run in the pinned acceptance lane",
    ),
]


@pytest.mark.parametrize(
    "project,version", (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_power_separation(tmp_path: Path, project: str, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), project_id=project, kicad_version=version, image=image
    )
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        HostedLog(root, f"native-power-separation-{project}"),
        case_names=("power-separation-fault", "power-separation-control"),
        stage_prefix="native-power-separation",
    )
    roles: tuple[tuple[int, ConnectorPinRole], ...] = ((1, "supply"), (2, "return"))
    interface = InterfaceRecord(
        id="power",
        revision="synthetic",
        pins=tuple(
            InterfacePin(
                number=str(number),
                signal=role,
                role=role,
                direction="passive",
                voltage_domain="synthetic",
                mating="synthetic",
                orientation="straight",
                mechanical_clearance="synthetic",
            )
            for number, role in roles
        ),
    )
    review = ConnectorInterfaceReview(
        reference="J1",
        disposition="interface",
        basis="Synthetic power pinout",
        interface_id="power",
        pin_map={"1": "1", "2": "2"},
        require_separate_power_roles=True,
    )
    for case in ("fault", "control"):
        for run in ("first", "repeat"):
            observed = context.observed_contracts[f"power-separation-{case}", run]
            assert observed.pin_functions["J1.1"] == "VCC"
            assert observed.pin_functions["J1.2"] == "GND"
            report = evaluate(observed, ("power",), (review,), {"power": interface})
            entry = next(item for item in report.entries if item.reference == "J1")
            assert (entry.status == "COVERED") == (case == "control")
            if case == "fault":
                assert any("share native net VCC" in issue for issue in entry.issues)


@pytest.mark.parametrize(
    "project,version", (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_common_power_contacts(tmp_path: Path, project: str, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), project_id=project, kicad_version=version, image=image
    )
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        HostedLog(root, f"native-common-power-{project}"),
        case_names=("power-separation-fault", "power-separation-control"),
        stage_prefix="native-common-power",
    )
    roles: tuple[ConnectorPinRole, ...] = ("supply", "return")
    for role in roles:
        interface = InterfaceRecord(
            id="power",
            revision="synthetic",
            pins=tuple(
                InterfacePin(
                    number=str(number),
                    signal=role,
                    role=role,
                    direction="passive",
                    voltage_domain="synthetic",
                    mating="synthetic",
                    orientation="straight",
                    mechanical_clearance="synthetic",
                )
                for number in (1, 2)
            ),
        )
        review = ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic common rail",
            interface_id="power",
            pin_map={"1": "1", "2": "2"},
            require_common_supply=role == "supply",
            require_common_return=role == "return",
        )
        for case in ("fault", "control"):
            for run in ("first", "repeat"):
                observed = context.observed_contracts[f"power-separation-{case}", run]
                report = evaluate(observed, ("power",), (review,), {"power": interface})
                entry = next(item for item in report.entries if item.reference == "J1")
                assert (entry.status == "COVERED") == (case == "fault")
                if case == "control":
                    assert any("one common net is required" in issue for issue in entry.issues)


@pytest.mark.parametrize(
    "project,version", (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_common_power_domains(tmp_path: Path, project: str, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), project_id=project, kicad_version=version, image=image
    )
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        HostedLog(root, f"native-power-domains-{project}"),
        case_names=("power-separation-fault", "power-separation-control"),
        stage_prefix="native-power-domains",
    )
    for distinct in (False, True):
        interface = InterfaceRecord(
            id="power",
            revision="synthetic",
            pins=tuple(
                InterfacePin(
                    number=str(number),
                    signal=f"contact-{number}",
                    role="supply",
                    direction="passive",
                    voltage_domain=f"rail-{number}" if distinct else "rail",
                    mating="synthetic",
                    orientation="straight",
                    mechanical_clearance="synthetic",
                )
                for number in (1, 2)
            ),
        )
        review = ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic rail domains",
            interface_id="power",
            pin_map={"1": "1", "2": "2"},
            require_common_power_domains=True,
        )
        for case in ("fault", "control"):
            for run in ("first", "repeat"):
                observed = context.observed_contracts[f"power-separation-{case}", run]
                report = evaluate(observed, ("power",), (review,), {"power": interface})
                entry = next(item for item in report.entries if item.reference == "J1")
                assert (entry.status == "COVERED") == (distinct or case == "fault")


@pytest.mark.parametrize(
    "project,version", (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_separate_power_domains(tmp_path: Path, project: str, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), project_id=project, kicad_version=version, image=image
    )
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        HostedLog(root, f"native-separated-domains-{project}"),
        case_names=("power-separation-fault", "power-separation-control"),
        stage_prefix="native-separated-domains",
    )
    for distinct in (False, True):
        roles: tuple[ConnectorPinRole, ...] = ("supply", "return")
        interface = InterfaceRecord(
            id="power",
            revision="synthetic",
            pins=tuple(
                InterfacePin(
                    number=str(number),
                    signal=role,
                    role=role,
                    direction="passive",
                    voltage_domain=f"rail-{number}" if distinct else "shared",
                    mating="synthetic",
                    orientation="straight",
                    mechanical_clearance="synthetic",
                )
                for number, role in enumerate(roles, start=1)
            ),
        )
        review = ConnectorInterfaceReview(
            reference="J1",
            disposition="interface",
            basis="Synthetic domain separation",
            interface_id="power",
            pin_map={"1": "1", "2": "2"},
            require_separate_power_domains=True,
        )
        for case in ("fault", "control"):
            for run in ("first", "repeat"):
                observed = context.observed_contracts[f"power-separation-{case}", run]
                report = evaluate(observed, ("power",), (review,), {"power": interface})
                entry = next(item for item in report.entries if item.reference == "J1")
                assert (entry.status == "COVERED") == (not distinct or case == "control")


@pytest.mark.parametrize(
    "project,version", (("controller", "10.0.0"), ("raspberry-pi-status-led", "10.0.5"))
)
def test_native_cross_connector_power_domains(tmp_path: Path, project: str, version: str) -> None:
    image = PINNED_NATIVE_KICAD_IMAGES[version]
    root, _ = synthetic_design_lint_project(
        tmp_path, DesignLintPolicy(), project_id=project, kicad_version=version, image=image
    )
    context = prepare_connector_return_fixture_context(
        root,
        project,
        image,
        HostedLog(root, f"native-cross-power-{project}"),
        case_names=("mapped-cross-return",),
        stage_prefix="native-cross-power",
    )
    for same_domain in (False, True):
        interfaces: dict[str, InterfaceRecord] = {}
        reviews: list[ConnectorInterfaceReview] = []
        for reference, numbers, domain in (
            ("J1", ("4", "1"), "domain-a"),
            ("J2", ("7", "9"), "domain-a" if same_domain else "domain-b"),
        ):
            interface = InterfaceRecord(
                id=reference,
                revision="synthetic",
                pins=tuple(
                    InterfacePin(
                        number=number,
                        signal=f"return-{number}",
                        role="return",
                        direction="passive",
                        voltage_domain=domain,
                        mating="synthetic",
                        orientation="straight",
                        mechanical_clearance="synthetic",
                    )
                    for number in numbers
                ),
            )
            interfaces[reference] = interface
            reviews.append(
                ConnectorInterfaceReview(
                    reference=reference,
                    disposition="interface",
                    basis="Synthetic grouped returns",
                    interface_id=reference,
                    pin_map={number: number for number in numbers},
                    require_separate_power_domains=True,
                    power_domain_comparison_group="group",
                    power_domain_comparison_basis="Synthetic isolation scope",
                )
            )
        reviews.append(
            ConnectorInterfaceReview(
                reference="J3", disposition="not_applicable", basis="Synthetic shield excluded"
            )
        )
        for run in ("first", "repeat"):
            observed = context.observed_contracts["mapped-cross-return", run]
            report = evaluate(observed, ("J1", "J2"), tuple(reviews), interfaces)
            for entry in report.entries:
                if entry.reference in {"J1", "J2"}:
                    assert (entry.status == "COVERED") == same_domain
                    if not same_domain:
                        assert any("joins reviewed domains" in issue for issue in entry.issues)

    for role in ("return", "supply"):
        interfaces = {}
        reviews = []
        for reference, numbers, target in (
            ("J1", ("1", "4"), "4" if role == "return" else "1"),
            ("J2", ("7", "9"), "7" if role == "return" else "9"),
        ):
            interface = InterfaceRecord(
                id=reference,
                revision="synthetic",
                pins=tuple(
                    InterfacePin(
                        number=number,
                        signal=f"contact-{number}",
                        role=role if number == target else "other",
                        direction="passive",
                        voltage_domain="shared-domain",
                        mating="synthetic",
                        orientation="straight",
                        mechanical_clearance="synthetic",
                    )
                    for number in numbers
                ),
            )
            interfaces[reference] = interface
            reviews.append(
                ConnectorInterfaceReview(
                    reference=reference,
                    disposition="interface",
                    basis="Synthetic common domain",
                    interface_id=reference,
                    pin_map={number: number for number in numbers},
                    require_group_common_power_domains=True,
                    power_domain_comparison_group="group",
                    power_domain_comparison_basis="Synthetic shared scope",
                )
            )
        reviews.append(
            ConnectorInterfaceReview(
                reference="J3", disposition="not_applicable", basis="Synthetic shield excluded"
            )
        )
        for run in ("first", "repeat"):
            observed = context.observed_contracts["mapped-cross-return", run]
            assert observed.nets["COMMON_RETURN"] == ("J1.4", "J2.7")
            report = evaluate(observed, tuple(interfaces), tuple(reviews), interfaces)
            for entry in report.entries:
                if entry.reference in {"J1", "J2"}:
                    assert (entry.status == "COVERED") == (role == "return")
                    if role == "supply":
                        assert any("spans native nets" in issue for issue in entry.issues)

    for enabled in (False, True):
        interfaces = {}
        reviews = []
        role_targets: tuple[tuple[str, tuple[str, ...], str, ConnectorPinRole], ...] = (
            ("J1", ("1", "4"), "4", "supply"),
            ("J2", ("7", "9"), "7", "return"),
        )
        for reference, numbers, target, role in role_targets:
            interface = InterfaceRecord(
                id=reference,
                revision="synthetic",
                pins=tuple(
                    InterfacePin(
                        number=number,
                        signal=f"contact-{number}",
                        role=role if number == target else "other",
                        direction="passive",
                        voltage_domain="shared",
                        mating="synthetic",
                        orientation="straight",
                        mechanical_clearance="synthetic",
                    )
                    for number in numbers
                ),
            )
            interfaces[reference] = interface
            reviews.append(
                ConnectorInterfaceReview(
                    reference=reference,
                    disposition="interface",
                    basis="Synthetic role separation",
                    interface_id=reference,
                    pin_map={number: number for number in numbers},
                    require_group_separate_power_roles=enabled,
                    power_domain_comparison_group="group" if enabled else None,
                    power_domain_comparison_basis="Synthetic scope" if enabled else None,
                    power_domain_group_members=("J1", "J2") if enabled else (),
                )
            )
        reviews.append(
            ConnectorInterfaceReview(
                reference="J3",
                disposition="not_applicable",
                basis="Synthetic shield excluded",
            )
        )
        for run in ("first", "repeat"):
            observed = context.observed_contracts["mapped-cross-return", run]
            report = evaluate(observed, tuple(interfaces), tuple(reviews), interfaces)
            for entry in report.entries:
                if entry.reference in {"J1", "J2"}:
                    assert (entry.status == "COVERED") == (not enabled)
                    if enabled:
                        assert any(
                            "share native net COMMON_RETURN" in issue for issue in entry.issues
                        )
