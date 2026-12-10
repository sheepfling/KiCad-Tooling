"""Pytest coverage for authored grounding and return-pin requirements."""

from __future__ import annotations

from collections.abc import Mapping

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisPending
from kicad_tooling.hwrepo.electrical import grounding_checks
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    GroundDomain,
    GroundingAnalysis,
    NetlistContract,
)
from kicad_tooling.hwrepo.return_nets import return_net_groups

pytestmark = [pytest.mark.design_lint, pytest.mark.return_path_lint]


def isolated_ground_inputs() -> tuple[GroundingAnalysis, NetlistContract]:
    requirement = GroundingAnalysis(
        basis="Independent synthetic pin requirements",
        domains=(
            GroundDomain(net="GND", pins=("U1.2", "J1.2")),
            GroundDomain(net="AGND", pins=("U2.2",)),
        ),
    )
    observed = NetlistContract(
        components={
            reference: ComponentContract(value="fixture", footprint="")
            for reference in ("U1", "U2", "J1")
        },
        nets={"GND": ("U1.2", "J1.2"), "AGND": ("U2.2",)},
    )
    return requirement, observed


def test_grounding_accepts_distinct_declared_domains() -> None:
    requirement, observed = isolated_ground_inputs()

    assert all(item.status == "PASS" for item in grounding_checks(requirement, observed))


@pytest.mark.parametrize(
    "nets",
    (
        {"GND": ("U1.2",), "AGND": ("U2.2",)},
        {"GND": ("U1.2", "J1.2", "U2.2")},
        {"GND": ("U1.2", "J1.2", "U1.3"), "AGND": ("U2.2",)},
        {"GND": ("U1.2", "J1.2"), "AGND": ("U2.2",), "SHORT": ("U1.2",)},
    ),
)
def test_grounding_rejects_missing_wrong_or_extra_pins(nets: Mapping[str, tuple[str, ...]]) -> None:
    requirement, observed = isolated_ground_inputs()
    changed = observed.model_copy(update={"nets": nets})

    assert any(item.status == "FAIL" for item in grounding_checks(requirement, changed))


def test_new_component_requires_ground_review_or_explicit_exemption() -> None:
    requirement, observed = isolated_ground_inputs()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": ComponentContract(value="1k", footprint=""),
            }
        }
    )

    assert grounding_checks(requirement, observed)[-1].status == "FAIL"
    exempt = requirement.model_copy(
        update={"exempt_components": {"R1": "Series resistor, no ground pin"}}
    )
    assert grounding_checks(exempt, observed)[-1].status == "PASS"
    contradictory = exempt.model_copy(
        update={"exempt_components": {"U1": "Contradictory exemption"}}
    )
    assert grounding_checks(contradictory, observed)[-1].status == "FAIL"


def test_numbered_connector_returns_need_pinout_review_even_if_connector_is_covered() -> None:
    observed = NetlistContract(
        components={
            reference: ComponentContract(value="Synthetic connector", footprint="")
            for reference in ("J1", "J2")
        },
        nets={
            "GND": ("J1.9", "J2.9"),
            "0V CTRL 1": ("J1.7",),
            "0V CTRL 2": ("J2.7",),
            "CTRL 1": ("J1.1",),
            "CTRL 2": ("J2.1",),
        },
    )
    groups = return_net_groups(observed)
    assert len(groups) == 1
    assert set(groups[0].nets) == {"0V CTRL 1", "0V CTRL 2"}

    requirement = GroundingAnalysis(
        basis="Independent synthetic connector pinout",
        domains=(GroundDomain(net="GND", pins=("J1.9", "J2.9")),),
    )
    checks = {row.id: row for row in grounding_checks(requirement, observed)}
    assert checks["grounding/GND"].status == "PASS"
    assert checks["grounding/component-coverage"].status == "PASS"
    assert checks["grounding/return-net-review"].status == "FAIL"
    assert "J1.7" in checks["grounding/return-net-review"].detail

    pending = grounding_checks(
        AnalysisPending(mode="pending", reason="Connector pinout review pending"), observed
    )
    assert pending[0].status == "NOT_CONFIGURED"
    assert "0V CTRL 1" in pending[0].detail

    reviewed = requirement.model_copy(
        update={
            "domains": (
                *requirement.domains,
                GroundDomain(net="0V CTRL 1", pins=("J1.7",)),
                GroundDomain(net="0V CTRL 2", pins=("J2.7",)),
            )
        }
    )
    assert all(row.status == "PASS" for row in grounding_checks(reviewed, observed))


def test_three_usb_signal_grounds_must_match_a_declared_common_net() -> None:
    observed = NetlistContract(
        components={
            reference: ComponentContract(value="Synthetic part", footprint="")
            for reference in ("U1", "J1", "J2", "J3")
        },
        nets={
            "GND": ("U1.2",),
            "USB1_GND": ("J1.4",),
            "USB2_GND": ("J2.4",),
            "USB3_GND": ("J3.4",),
            "USB1_SHIELD": ("J1.5",),
            "USB2_SHIELD": ("J2.5",),
            "USB3_SHIELD": ("J3.5",),
            "USB1_DP": ("J1.3",),
        },
    )
    groups = return_net_groups(observed)
    assert len(groups) == 1
    assert set(groups[0].nets) == {"USB1_GND", "USB2_GND", "USB3_GND"}

    requirement = GroundingAnalysis(
        basis="Synthetic approved pinout requires one signal-ground domain",
        domains=(GroundDomain(net="GND", pins=("U1.2", "J1.4", "J2.4", "J3.4")),),
    )
    checks = {row.id: row for row in grounding_checks(requirement, observed)}
    assert checks["grounding/GND"].status == "FAIL"
    assert checks["grounding/component-coverage"].status == "PASS"
    assert checks["grounding/return-net-review"].status == "FAIL"

    fixed_nets = {
        name: pins
        for name, pins in observed.nets.items()
        if name not in {"GND", "USB1_GND", "USB2_GND", "USB3_GND"}
    }
    fixed = observed.model_copy(
        update={"nets": {**fixed_nets, "GND": ("U1.2", "J1.4", "J2.4", "J3.4")}}
    )
    assert not return_net_groups(fixed)
    assert all(row.status == "PASS" for row in grounding_checks(requirement, fixed))


def test_separate_serial_returns_pass_when_isolation_is_declared() -> None:
    observed = NetlistContract(
        components={
            reference: ComponentContract(value="Synthetic part", footprint="")
            for reference in ("U1", "U2", "J1", "J2")
        },
        nets={
            "SERIAL_1_GND": ("U1.3", "J1.5"),
            "SERIAL_2_GND": ("U2.3", "J2.5"),
        },
    )
    assert set(return_net_groups(observed)[0].nets) == {"SERIAL_1_GND", "SERIAL_2_GND"}

    isolated = GroundingAnalysis(
        basis="Synthetic approved pinout requires separate isolated returns",
        domains=(
            GroundDomain(net="SERIAL_1_GND", pins=("U1.3", "J1.5")),
            GroundDomain(net="SERIAL_2_GND", pins=("U2.3", "J2.5")),
        ),
    )
    assert all(row.status == "PASS" for row in grounding_checks(isolated, observed))

    common = GroundingAnalysis(
        basis="Synthetic approved pinout requires common returns",
        domains=(GroundDomain(net="SERIAL_1_GND", pins=("U1.3", "J1.5", "U2.3", "J2.5")),),
    )
    checks = {row.id: row for row in grounding_checks(common, observed)}
    assert checks["grounding/SERIAL_1_GND"].status == "FAIL"
    assert checks["grounding/return-net-review"].status == "FAIL"


def test_neutral_net_names_do_not_hide_a_required_common_return() -> None:
    components = {
        reference: ComponentContract(value="Synthetic part", footprint="")
        for reference in ("U1", "J1", "J2")
    }
    pins = ("U1.2", "J1.4", "J2.4")
    split = NetlistContract(
        components=components,
        nets={"N_A": ("U1.2", "J1.4"), "N_B": ("J2.4",)},
    )
    common = NetlistContract(components=components, nets={"N_COMMON": pins})
    requirement = GroundingAnalysis(
        basis="Synthetic approved pinout requires one common return domain",
        domains=(GroundDomain(net="N_COMMON", pins=pins),),
    )

    split_checks = {row.id: row for row in grounding_checks(requirement, split)}
    common_checks = {row.id: row for row in grounding_checks(requirement, common)}

    assert split_checks["grounding/N_COMMON"].status == "FAIL"
    assert split_checks["grounding/component-coverage"].status == "PASS"
    assert "grounding/return-net-review" not in split_checks
    assert all(row.status == "PASS" for row in common_checks.values())


def test_native_return_pin_functions_require_pin_level_grounding_coverage() -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic DB9", footprint="")},
        nets={"RETURN_A": ("J1.7",), "RETURN_B": ("J1.9",)},
        pin_functions={"J1.7": "GND", "J1.9": "GND"},
    )
    partial = GroundingAnalysis(
        basis="Synthetic approved connector pinout covers pin 7 only",
        domains=(GroundDomain(net="RETURN_A", pins=("J1.7",)),),
    )

    checks = {row.id: row for row in grounding_checks(partial, observed)}

    assert checks["grounding/RETURN_A"].status == "PASS"
    assert checks["grounding/return-pin-coverage"].status == "FAIL"
    assert "J1.9" in checks["grounding/return-pin-coverage"].detail
    assert checks["grounding/component-coverage"].status == "PASS"
    assert "grounding/return-net-review" not in checks


def test_return_pin_coverage_accepts_complete_domains_or_exact_reasoned_exceptions() -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic DB9", footprint="")},
        nets={"RETURN_A": ("J1.7",), "RETURN_B": ("J1.9",)},
        pin_functions={"J1.7": "GND", "J1.9": "GND"},
    )
    complete = GroundingAnalysis(
        basis="Synthetic approved pinout keeps both returns in reviewed domains",
        domains=(
            GroundDomain(net="RETURN_A", pins=("J1.7",)),
            GroundDomain(net="RETURN_B", pins=("J1.9",)),
        ),
    )
    exception = GroundingAnalysis(
        basis="Synthetic approved pinout explicitly reviews isolated pin 9",
        domains=(GroundDomain(net="RETURN_A", pins=("J1.7",)),),
        reviewed_return_pin_exceptions={"J1.9": "Pin 9 is intentionally isolated"},
    )

    for requirement in (complete, exception):
        checks = {row.id: row for row in grounding_checks(requirement, observed)}
        assert checks["grounding/return-pin-coverage"].status == "PASS"
        assert checks["grounding/component-coverage"].status == "PASS"

    stale = exception.model_copy(
        update={
            "reviewed_return_pin_exceptions": {
                "J1.8": "Old connector pinout",
            }
        }
    )
    stale_check = {row.id: row for row in grounding_checks(stale, observed)}[
        "grounding/return-pin-coverage"
    ]
    assert stale_check.status == "FAIL"
    assert "J1.8" in stale_check.detail


def test_pending_grounding_names_native_return_pins_and_their_net_assignments() -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic connector", footprint="")},
        nets={"RETURN_A": ("J1.7",), "RETURN_B": ("J1.9",)},
        pin_functions={"J1.7": "GND", "J1.9": "RTN"},
    )

    pending = grounding_checks(
        AnalysisPending(mode="pending", reason="Connector pinout review pending"), observed
    )

    assert pending[0].status == "NOT_CONFIGURED"
    assert "J1.7 (GND; net(s)=RETURN_A)" in pending[0].detail
    assert "J1.9 (RTN; net(s)=RETURN_B)" in pending[0].detail


def test_pending_grounding_lists_all_four_port_db9_return_assignments() -> None:
    references = tuple(f"J{port}" for port in range(1, 5))
    nets = {f"0V PWM {port}": (f"J{port}.7", f"J{port}.9") for port in range(1, 5)}
    pin_functions = {pin: "GND" for port in range(1, 5) for pin in (f"J{port}.7", f"J{port}.9")}
    observed = NetlistContract(
        components={
            reference: ComponentContract(value="Synthetic DB9", footprint="")
            for reference in references
        },
        nets=nets,
        pin_functions=pin_functions,
    )

    pending = grounding_checks(
        AnalysisPending(mode="pending", reason="Grounding contract not authored"), observed
    )[0]
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
        }
    )
    repeated = grounding_checks(
        AnalysisPending(mode="pending", reason="Grounding contract not authored"), reordered
    )[0]

    assert pending.status == "NOT_CONFIGURED"
    assert pending == repeated
    assert "Possible split returns need connector-pinout review" in pending.detail
    for port in range(1, 5):
        net = f"0V PWM {port}"
        assert f"{net}" in pending.detail
        assert f"J{port}.7 (GND; net(s)={net})" in pending.detail
        assert f"J{port}.9 (GND; net(s)={net})" in pending.detail
    assert "must be common" not in pending.detail


def test_return_pin_contract_rejects_domain_exception_overlap_case_insensitively() -> None:
    with pytest.raises(ValueError, match="both assigned to a ground domain and excepted"):
        GroundingAnalysis(
            basis="Conflicting synthetic return pin declaration",
            domains=(GroundDomain(net="RETURN_A", pins=("J1.7",)),),
            reviewed_return_pin_exceptions={"j1.7": "Contradictory exception"},
        )


def test_neutral_net_names_preserve_explicitly_isolated_return_domains() -> None:
    components = {
        reference: ComponentContract(value="Synthetic part", footprint="")
        for reference in ("U1", "U2", "J1", "J2")
    }
    first_domain = ("U1.3", "J1.5")
    second_domain = ("U2.3", "J2.5")
    isolated = NetlistContract(
        components=components,
        nets={"N_A": first_domain, "N_B": second_domain},
    )
    shorted = NetlistContract(
        components=components,
        nets={"N_SHARED": (*first_domain, *second_domain)},
    )
    requirement = GroundingAnalysis(
        basis="Synthetic approved pinout requires isolated return domains",
        domains=(
            GroundDomain(net="N_A", pins=first_domain),
            GroundDomain(net="N_B", pins=second_domain),
        ),
    )

    isolated_checks = {row.id: row for row in grounding_checks(requirement, isolated)}
    shorted_checks = {row.id: row for row in grounding_checks(requirement, shorted)}

    assert all(row.status == "PASS" for row in isolated_checks.values())
    assert shorted_checks["grounding/N_A"].status == "FAIL"
    assert shorted_checks["grounding/N_B"].status == "FAIL"
    assert shorted_checks["grounding/component-coverage"].status == "PASS"
    assert "grounding/return-net-review" not in shorted_checks


def test_one_stray_usb_return_is_caught_by_the_declared_pinout() -> None:
    observed = NetlistContract(
        components={
            reference: ComponentContract(value="Synthetic part", footprint="")
            for reference in ("U1", "J1", "J2", "J3")
        },
        nets={"GND": ("U1.2", "J1.4", "J2.4"), "USB3_GND": ("J3.4",)},
    )
    assert not return_net_groups(observed)

    requirement = GroundingAnalysis(
        basis="Synthetic approved pinout requires one signal-ground domain",
        domains=(GroundDomain(net="GND", pins=("U1.2", "J1.4", "J2.4", "J3.4")),),
    )
    checks = {row.id: row for row in grounding_checks(requirement, observed)}
    assert checks["grounding/GND"].status == "FAIL"
    assert checks["grounding/component-coverage"].status == "PASS"
    assert "grounding/return-net-review" not in checks


def test_protocol_numbers_and_shields_are_not_return_group_indices() -> None:
    observed = NetlistContract(
        components={},
        nets={
            "RS232_GND": ("J1.5",),
            "RS485_GND": ("J2.5",),
            "USB1_SHIELD": ("J3.5",),
            "USB2_SHIELD": ("J4.5",),
        },
    )

    assert not return_net_groups(observed)


def test_misleading_return_names_need_reasoned_exceptions_and_no_stale_waiver() -> None:
    observed = NetlistContract(
        components={"J1": ComponentContract(value="Synthetic connector", footprint="")},
        nets={
            "GND": ("J1.9",),
            "RETURN STATUS 1": ("J1.1",),
            "RETURN STATUS 2": ("J1.2",),
        },
    )
    requirement = GroundingAnalysis(
        basis="Synthetic pinout distinguishes logic status from ground",
        domains=(GroundDomain(net="GND", pins=("J1.9",)),),
        reviewed_return_exceptions={
            "RETURN STATUS 1": "Logic status, not a return",
            "RETURN STATUS 2": "Logic status, not a return",
        },
    )
    assert all(row.status == "PASS" for row in grounding_checks(requirement, observed))

    stale = requirement.model_copy(
        update={
            "reviewed_return_exceptions": {
                **requirement.reviewed_return_exceptions,
                "RETURN STATUS 3": "Old pinout",
            }
        }
    )
    review = next(
        row for row in grounding_checks(stale, observed) if row.id.endswith("return-net-review")
    )
    assert review.status == "FAIL"

    with pytest.raises(ValueError):
        GroundingAnalysis(
            basis="Conflicting synthetic declaration",
            domains=(GroundDomain(net="GND", pins=("J1.9",)),),
            reviewed_return_exceptions={"GND": "Contradiction"},
        )
