"""Synthetic regressions for the same-net two-pin fuse review rule."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_role_models import (
    ComponentRoleBinding,
    ComponentRoleMap,
    ComponentRolePin,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.models import (
    ComponentContract,
    ContractCoachReport,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
    NetlistContract,
)
from kicad_tooling.hwrepo.two_pin_fuses import two_pin_fuses_on_same_net

pytestmark = [
    pytest.mark.component_lint,
    pytest.mark.design_lint,
]


def fuse_netlist(
    *,
    same_net: bool = True,
    dnp: tuple[str, ...] = (),
    omit_inventory: tuple[str, ...] = (),
    ambiguous: tuple[str, ...] = (),
    multi_pin: tuple[str, ...] = (),
    symbols: Mapping[str, str] | None = None,
) -> NetlistContract:
    symbols = symbols or {"F1": "Device:Fuse", "F2": "Device:Polyfuse"}
    components = {
        reference: ComponentContract(value="1A", footprint="Synthetic:Fuse_1206")
        for reference in symbols
    }
    pin_numbers = {
        reference: ("1", "2", "3") if reference in multi_pin else ("1", "2")
        for reference in symbols
        if reference not in omit_inventory
    }
    nets: dict[str, tuple[str, ...]] = {}
    for reference in symbols:
        if reference in dnp or reference in omit_inventory:
            continue
        first = f"{reference}.1"
        second = f"{reference}.2"
        if reference in multi_pin:
            third = f"{reference}.3"
        if same_net:
            pins = (first, second, third) if reference in multi_pin else (first, second)
            nets[f"BYPASSED_{reference}"] = pins
        else:
            nets[f"{reference}_INPUT"] = (first,)
            nets[f"{reference}_OUTPUT"] = (second,)
        if reference in ambiguous:
            nets[f"ALSO_{reference}"] = (second,)
    return NetlistContract(
        components=components,
        nets=nets,
        dnp_components=dnp,
        component_symbols=symbols,
        component_pin_numbers=pin_numbers,
    )


def lint_report(
    observed: NetlistContract,
    policy: DesignLintPolicy | None = None,
) -> object:
    serialized = observed.model_dump_json().encode("utf-8")
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-two-pin-fuses",
        netlist_sha256=hashlib.sha256(serialized).hexdigest(),
        observed=observed,
    )
    return evaluate(coach.project_id, coach, policy or DesignLintPolicy())


def custom_fuse_role_map(*, function_1: str = "P1") -> ComponentRoleMap:
    """Map an exact synthetic custom fuse with its complete passive pin inventory."""
    return ComponentRoleMap(
        entries=(
            ComponentRoleBinding(
                part_id="training-fuse",
                symbol="Training:Fuse_2pin",
                footprint="Training:Fuse_1206",
                role="fuse",
                pins=(
                    ComponentRolePin(number="1", function=function_1, electrical_type="passive"),
                    ComponentRolePin(number="2", function="P2", electrical_type="passive"),
                ),
                basis="Synthetic project-approved custom fuse identity",
            ),
        )
    )


def custom_fuse_netlist(*, same_net: bool = True, dnp: bool = False) -> NetlistContract:
    """Build a custom fuse source whose identity must be supplied by the role map."""
    nets = {"BYPASSED": ("F1.1", "F1.2")} if same_net else {"INPUT": ("F1.1",), "OUTPUT": ("F1.2",)}
    return NetlistContract(
        components={
            "F1": ComponentContract(
                value="1A", footprint="Training:Fuse_1206", part_id="training-fuse"
            )
        },
        nets=nets,
        dnp_components=("F1",) if dnp else (),
        component_symbols={"F1": "Training:Fuse_2pin"},
        component_pin_numbers={"F1": ("1", "2")},
        pin_functions={"F1.1": "P1", "F1.2": "P2"},
        pin_electrical_types={"F1.1": "passive", "F1.2": "passive"},
    )


@pytest.mark.design_lint_rule(rule_id="component.two_pin_fuse_same_net")
def test_custom_fuse_role_requires_passive_native_pins() -> None:
    with pytest.raises(ValidationError, match="fuse role requires two native passive pins"):
        ComponentRoleBinding(
            part_id="training-fuse",
            symbol="Training:Fuse_2pin",
            footprint="Training:Fuse_1206",
            role="fuse",
            pins=(
                ComponentRolePin(number="1", function="P1", electrical_type="passive"),
                ComponentRolePin(number="2", function="P2", electrical_type="input"),
            ),
            basis="Synthetic custom fuse must declare passive contacts",
        )


def test_native_schematic_sources_match_reviewed_hashes() -> None:
    fixture_root = Path(__file__).parents[1] / "tests/fixtures/design_lint/two-pin-fuses"
    expected = {
        "same-net-fuse.kicad_sch": "b69792902442ef89c103f5a4b783b73633b88d9519ab01c5b77df9b654df62ca",
        "distinct-nets-fuse.kicad_sch": "c9c6afa14db03137c1bbc78b82875d159f79b5ebabbb7ea21c6eac1e33fc6edb",
        "same-net-polyfuse.kicad_sch": "1537a762c427dbc77e3afb35fd2faecb494e69674b8ca3f7e04e7497fd96e3ad",
        "distinct-nets-polyfuse.kicad_sch": "f4d7ba7f0d27d295c725f2286dace93fa4163b3dbb04130d0c913f05660fc037",
        "custom-mapped-same-net-fuse.kicad_sch": "b57540f040e6c904478e45845889a162f91fa86215c0ffef754fc01b17b8fcca",
        "custom-mapped-distinct-nets-fuse.kicad_sch": "a1fb8fff75fd94a4b5522e77c813b77e256b1cc41e1d8f40062e7a5ea117c2b7",
    }
    actual = {
        name: hashlib.sha256((fixture_root / name).read_bytes()).hexdigest() for name in expected
    }
    assert actual == expected


def test_detects_exact_fuse_and_polyfuse_families_on_one_net() -> None:
    observed = fuse_netlist()
    candidates = two_pin_fuses_on_same_net(observed)
    assert [(item.reference, item.kind, item.value) for item in candidates] == [
        ("F1", "fuse", "1A"),
        ("F2", "polyfuse", "1A"),
    ]

    report = lint_report(observed)
    findings = [
        item for item in report.findings if item.rule_id == "component.two_pin_fuse_same_net"
    ]
    assert report.status == "REVIEW"
    assert len(findings) == 2
    fuse_finding = next(item for item in findings if item.subject.startswith("F1 "))
    assert fuse_finding.mode == "review"
    assert fuse_finding.evidence["symbol"] == ("Device:Fuse",)
    assert fuse_finding.evidence["component_kind"] == ("fuse",)
    assert fuse_finding.evidence["net"] == ("BYPASSED_F1",)
    assert fuse_finding.evidence["pin_assignments"] == (
        "F1.1 -> BYPASSED_F1",
        "F1.2 -> BYPASSED_F1",
    )
    assert "does not establish that the topology is wrong" in fuse_finding.message


@pytest.mark.design_lint_rule(rule_id="component.two_pin_fuse_same_net")
def test_exact_project_role_map_reviews_custom_fuse_bypassed_by_one_net() -> None:
    observed = custom_fuse_netlist()
    role_map = custom_fuse_role_map()
    candidates = two_pin_fuses_on_same_net(observed, role_map)

    assert [(item.reference, item.kind, item.role_binding) for item in candidates] == [
        ("F1", "fuse", role_map.entries[0])
    ]
    report = lint_report(observed, DesignLintPolicy(component_role_map=role_map))
    finding = next(
        item for item in report.findings if item.rule_id == "component.two_pin_fuse_same_net"
    )
    assert report.status == "REVIEW"
    assert finding.evidence["symbol"] == ("Training:Fuse_2pin",)
    assert finding.evidence["classified_role"] == ("fuse",)
    assert finding.evidence["role_part_id"] == ("training-fuse",)
    assert finding.evidence["pin_assignments"] == (
        "F1.1 -> BYPASSED",
        "F1.2 -> BYPASSED",
    )


@pytest.mark.design_lint_rule(rule_id="component.two_pin_fuse_same_net")
@pytest.mark.parametrize(
    "observed, role_map, expected_status",
    (
        pytest.param(
            custom_fuse_netlist(same_net=False),
            custom_fuse_role_map(),
            "PASS",
            id="separate-nets",
        ),
        pytest.param(custom_fuse_netlist(dnp=True), custom_fuse_role_map(), "PASS", id="dnp"),
        pytest.param(
            custom_fuse_netlist(),
            custom_fuse_role_map(function_1="WRONG"),
            "BLOCKED",
            id="stale-pin-map",
        ),
        pytest.param(custom_fuse_netlist(), None, "PASS", id="unmapped-custom-symbol"),
    ),
)
def test_custom_fuse_controls_require_current_exact_role_map(
    observed: NetlistContract,
    role_map: ComponentRoleMap | None,
    expected_status: str,
) -> None:
    candidates = two_pin_fuses_on_same_net(observed, role_map)
    report = lint_report(observed, DesignLintPolicy(component_role_map=role_map))

    assert candidates == ()
    assert report.status == expected_status
    assert "component.two_pin_fuse_same_net" not in {item.rule_id for item in report.findings}


def test_exact_fuse_symbol_is_not_limited_to_f_reference_prefix() -> None:
    observed = fuse_netlist(symbols={"U1": "Device:Fuse"})

    candidates = two_pin_fuses_on_same_net(observed)
    assert [(item.reference, item.kind) for item in candidates] == [("U1", "fuse")]
    findings = [
        item
        for item in lint_report(observed).findings
        if item.rule_id == "component.two_pin_fuse_same_net"
    ]
    assert len(findings) == 1
    assert findings[0].subject.startswith("U1 ")


def test_distinct_pin_nets_are_the_no_finding_control() -> None:
    report = lint_report(fuse_netlist(same_net=False))
    assert "component.two_pin_fuse_same_net" not in {item.rule_id for item in report.findings}
    assert report.status == "PASS"


def test_skips_dnp_incomplete_ambiguous_and_unsupported_symbols() -> None:
    observed = fuse_netlist(
        dnp=("F1",),
        omit_inventory=("F2",),
        ambiguous=("F3",),
        multi_pin=("F4",),
        symbols={
            "F1": "Device:Fuse",
            "F2": "Device:Polyfuse_Small",
            "F3": "Device:Fuse",
            "F4": "Device:Polyfuse",
            "F5": "Synthetic:Fuse",
            "R1": "Device:R",
            "D1": "Device:D",
        },
    )
    assert two_pin_fuses_on_same_net(observed) == ()
    assert "component.two_pin_fuse_same_net" not in {
        item.rule_id for item in lint_report(observed).findings
    }


def test_rule_policy_and_exact_ignore_are_project_configurable() -> None:
    observed = fuse_netlist()
    rule_id = "component.two_pin_fuse_same_net"
    original = lint_report(observed)
    finding = next(item for item in original.findings if item.rule_id == rule_id)

    blocked = lint_report(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=rule_id,
                    mode="block",
                    reason="Synthetic policy requires disposition of bypassed protection parts",
                ),
            )
        ),
    )
    assert blocked.status == "FAIL"

    disabled = lint_report(
        observed,
        DesignLintPolicy(
            rules=(
                DesignLintRuleOverride(
                    rule_id=rule_id,
                    mode="off",
                    reason="Synthetic configuration fixture disables this prompt",
                ),
            )
        ),
    )
    assert disabled.status == "PASS"
    assert next(item for item in disabled.findings if item.rule_id == rule_id).disposition == (
        "RULE_OFF"
    )

    ignored = lint_report(
        observed,
        DesignLintPolicy(
            ignores=(
                DesignLintIgnore(
                    rule_id=rule_id,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic project review accepts this explicit bypass",
                ),
            )
        ),
    )
    ignored_finding = next(
        item for item in ignored.findings if item.fingerprint == finding.fingerprint
    )
    assert ignored_finding.disposition == "IGNORED"


def test_order_is_stable_and_splitting_one_component_clears_only_its_finding() -> None:
    source = fuse_netlist()
    original = lint_report(source)
    reordered_source = source.model_copy(
        update={
            "components": dict(reversed(tuple(source.components.items()))),
            "nets": dict(reversed(tuple(source.nets.items()))),
            "component_symbols": dict(reversed(tuple(source.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(source.component_pin_numbers.items()))),
        }
    )
    reordered = lint_report(reordered_source)
    rule_id = "component.two_pin_fuse_same_net"
    original_findings = {
        item.subject: (item.fingerprint, item.evidence)
        for item in original.findings
        if item.rule_id == rule_id
    }
    reordered_findings = {
        item.subject: (item.fingerprint, item.evidence)
        for item in reordered.findings
        if item.rule_id == rule_id
    }
    assert len(original_findings) == 2
    assert reordered_findings == original_findings

    split_nets = dict(source.nets)
    del split_nets["BYPASSED_F1"]
    split_nets["F1_INPUT"] = ("F1.1",)
    split_nets["F1_OUTPUT"] = ("F1.2",)
    split_report = lint_report(source.model_copy(update={"nets": split_nets}))
    remaining = {
        item.subject: (item.fingerprint, item.evidence)
        for item in split_report.findings
        if item.rule_id == rule_id
    }
    expected_f2 = {
        subject: details
        for subject, details in original_findings.items()
        if subject.startswith("F2 ")
    }
    assert remaining == expected_f2
