"""Exact project-map regressions for custom transformer winding groups."""

from __future__ import annotations

import hashlib
from dataclasses import replace

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.component_transformer_winding_map import (
    evaluate_transformer_winding_map_entry,
)
from kicad_tooling.hwrepo.component_transformer_winding_map_models import (
    TransformerWindingMap,
    TransformerWindingMapRequirement,
)
from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_component_transformer_map_candidate_evidence import (
    TransformerWindingMapFindingEvidence,
)
from kicad_tooling.hwrepo.models import (
    ContractCoachReport,
    DesignLintIgnore,
    DesignLintPolicy,
    DesignLintRuleOverride,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from tests.transformer_winding_map_support import (
    custom_transformer_netlist,
    transformer_winding_map,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]

MAP_MISMATCH_RULE = "component.transformer_winding_map_mismatch"
SHARED_NET_RULE = "component.mapped_transformer_winding_groups_share_net"


@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
@pytest.mark.parametrize("pin", ("T1.1", "T1.2", "T1.3", "T1.4"))
def test_open_winding_pin_invalidates_map_instead_of_proving_overlap(pin: str) -> None:
    source = custom_transformer_netlist()
    contradictory = source.model_copy(update={"unconnected_nets": {"open": (pin.lower(),)}})
    report = _report(contradictory, transformer_winding_map())
    assert MAP_MISMATCH_RULE in {item.rule_id for item in report.findings}
    assert SHARED_NET_RULE not in {item.rule_id for item in report.findings}
    assert SHARED_NET_RULE in {
        item.rule_id for item in _report(source, transformer_winding_map()).findings
    }


def _report(
    observed: NetlistContract,
    winding_map: TransformerWindingMap | None = None,
    *,
    policy: DesignLintPolicy | None = None,
):
    serialized = observed.model_dump_json().encode("utf-8")
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="synthetic-custom-transformer",
        netlist_sha256=hashlib.sha256(serialized).hexdigest(),
        observed=observed,
    )
    config = policy or DesignLintPolicy(transformer_winding_map=winding_map)
    return evaluate(coach.project_id, coach, config)


@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
def test_mapped_custom_transformer_cross_side_net_is_reviewed() -> None:
    report = _report(custom_transformer_netlist(), transformer_winding_map())
    findings = [item for item in report.findings if item.rule_id == SHARED_NET_RULE]

    assert report.status == "REVIEW"
    assert MAP_MISMATCH_RULE not in {item.rule_id for item in report.findings}
    assert len(findings) == 1
    assert findings[0].subject == "T1: mapped sides primary / secondary share CROSS_SIDE"
    assert findings[0].evidence["shared_net"] == ("CROSS_SIDE",)
    assert findings[0].evidence["shared_sides"] == ("primary", "secondary")
    assert findings[0].evidence["pin_assignments"] == (
        "T1.1 (primary) -> CROSS_SIDE",
        "T1.3 (secondary) -> CROSS_SIDE",
    )
    assert "does not assert that sides must be isolated" in findings[0].message


@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
def test_exact_map_control_and_unmapped_custom_symbol_are_quiet() -> None:
    mapped = _report(custom_transformer_netlist(shared_net=False), transformer_winding_map())
    unmapped = _report(custom_transformer_netlist())
    rule_ids = {MAP_MISMATCH_RULE, SHARED_NET_RULE}

    assert not rule_ids & {item.rule_id for item in mapped.findings}
    assert not rule_ids & {item.rule_id for item in unmapped.findings}
    assert mapped.status == "PASS"
    assert unmapped.status == "PASS"


@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
def test_configured_winding_map_blocks_when_native_netlist_is_missing() -> None:
    coach = ContractCoachReport(
        status="BLOCKED",
        project_id="synthetic-missing-transformer-netlist",
        issues=("Synthetic native netlist unavailable",),
    )

    report = evaluate(
        coach.project_id,
        coach,
        DesignLintPolicy(transformer_winding_map=transformer_winding_map()),
    )

    assert report.status == "BLOCKED"
    assert any(
        "transformer winding map cannot be checked without source-bound native netlist evidence"
        in issue
        for issue in report.issues
    )


@pytest.mark.parametrize(
    ("mutation", "expected_text"),
    [
        pytest.param("part_id", "PART_ID", id="part-id"),
        pytest.param("symbol", "symbol", id="symbol"),
        pytest.param("inventory", "inventory", id="inventory"),
        pytest.param("extra_inventory", "inventory", id="extra-inventory"),
        pytest.param("function", "function", id="function"),
        pytest.param("type", "electrical type", id="electrical-type"),
        pytest.param("open", "net assignments", id="open-pin"),
        pytest.param("ambiguous", "net assignments", id="ambiguous-pin"),
    ],
)
@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
def test_stale_or_incomplete_custom_transformer_map_is_reviewed(
    mutation: str,
    expected_text: str,
) -> None:
    observed = custom_transformer_netlist()
    if mutation == "part_id":
        components = dict(observed.components)
        components["T1"] = components["T1"].model_copy(update={"part_id": "OTHER"})
        observed = observed.model_copy(update={"components": components})
    elif mutation == "symbol":
        observed = observed.model_copy(update={"component_symbols": {"T1": "Synthetic:Other"}})
    elif mutation == "inventory":
        observed = observed.model_copy(update={"component_pin_numbers": {"T1": ("1", "2", "3")}})
    elif mutation == "extra_inventory":
        observed = observed.model_copy(
            update={"component_pin_numbers": {"T1": ("1", "2", "3", "4", "5")}}
        )
    elif mutation == "function":
        observed = observed.model_copy(
            update={"pin_functions": {**observed.pin_functions, "T1.1": "WRONG"}}
        )
    elif mutation == "type":
        observed = observed.model_copy(
            update={"pin_electrical_types": {**observed.pin_electrical_types, "T1.1": "input"}}
        )
    elif mutation == "open":
        nets = dict(observed.nets)
        nets.pop("CROSS_SIDE")
        observed = observed.model_copy(update={"nets": nets})
    elif mutation == "ambiguous":
        observed = observed.model_copy(update={"nets": {**observed.nets, "EXTRA": ("T1.3",)}})

    report = _report(observed, transformer_winding_map())
    mismatch = next(item for item in report.findings if item.rule_id == MAP_MISMATCH_RULE)

    assert expected_text in " ".join(mismatch.evidence["mapping_issues"])
    assert SHARED_NET_RULE not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
def test_rule_mode_and_exact_ignore_are_project_configurable() -> None:
    fault = custom_transformer_netlist()
    map_config = transformer_winding_map()
    default = _report(fault, map_config)
    finding = next(item for item in default.findings if item.rule_id == SHARED_NET_RULE)
    blocked = _report(
        fault,
        policy=DesignLintPolicy(
            transformer_winding_map=map_config,
            rules=(
                DesignLintRuleOverride(
                    rule_id=SHARED_NET_RULE,
                    mode="block",
                    reason="Synthetic project requires review of custom transformer side nets",
                ),
            ),
        ),
    )
    ignored = _report(
        fault,
        policy=DesignLintPolicy(
            transformer_winding_map=map_config,
            ignores=(
                DesignLintIgnore(
                    rule_id=SHARED_NET_RULE,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic fixture accepts an intentional common reference",
                ),
            ),
        ),
    )
    disabled = _report(
        fault,
        policy=DesignLintPolicy(
            transformer_winding_map=map_config,
            rules=(
                DesignLintRuleOverride(
                    rule_id=SHARED_NET_RULE,
                    mode="off",
                    reason="Synthetic fixture disables this review",
                ),
            ),
        ),
    )

    assert default.status == "REVIEW"
    assert blocked.status == "FAIL"
    assert (
        next(item for item in blocked.findings if item.rule_id == SHARED_NET_RULE).mode == "block"
    )
    assert (
        next(item for item in ignored.findings if item.rule_id == SHARED_NET_RULE).disposition
        == "IGNORED"
    )
    assert (
        next(item for item in disabled.findings if item.rule_id == SHARED_NET_RULE).disposition
        == "RULE_OFF"
    )


@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
def test_map_mismatch_obeys_project_modes_and_exact_ignore() -> None:
    observed = custom_transformer_netlist(shared_net=False)
    source_map = transformer_winding_map()
    requirement = source_map.requirements[0].model_copy(
        update={"expected_part_id": "SYNTH-TX-OTHER"}
    )
    stale_map = source_map.model_copy(update={"requirements": (requirement,)})
    default = _report(observed, stale_map)
    finding = next(item for item in default.findings if item.rule_id == MAP_MISMATCH_RULE)
    blocked = _report(
        observed,
        policy=DesignLintPolicy(
            transformer_winding_map=stale_map,
            rules=(
                DesignLintRuleOverride(
                    rule_id=MAP_MISMATCH_RULE,
                    mode="block",
                    reason="Synthetic project requires a current transformer pin map",
                ),
            ),
        ),
    )
    ignored = _report(
        observed,
        policy=DesignLintPolicy(
            transformer_winding_map=stale_map,
            ignores=(
                DesignLintIgnore(
                    rule_id=MAP_MISMATCH_RULE,
                    fingerprint=finding.fingerprint,
                    reason="Synthetic project reviewed this intentional source mismatch",
                ),
            ),
        ),
    )
    disabled = _report(
        observed,
        policy=DesignLintPolicy(
            transformer_winding_map=stale_map,
            rules=(
                DesignLintRuleOverride(
                    rule_id=MAP_MISMATCH_RULE,
                    mode="off",
                    reason="Synthetic project disables this review",
                ),
            ),
        ),
    )

    assert default.status == "REVIEW"
    assert blocked.status == "FAIL"
    assert (
        next(item for item in blocked.findings if item.rule_id == MAP_MISMATCH_RULE).mode == "block"
    )
    assert (
        next(item for item in ignored.findings if item.rule_id == MAP_MISMATCH_RULE).disposition
        == "IGNORED"
    )
    assert (
        next(item for item in disabled.findings if item.rule_id == MAP_MISMATCH_RULE).disposition
        == "RULE_OFF"
    )


@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
def test_map_and_netlist_order_do_not_change_review_evidence() -> None:
    observed = custom_transformer_netlist()
    requirement = transformer_winding_map().requirements[0]
    reversed_map = transformer_winding_map().model_copy(
        update={
            "requirements": (
                requirement.model_copy(
                    update={
                        "sides": tuple(
                            side.model_copy(update={"pins": tuple(reversed(side.pins))})
                            for side in reversed(requirement.sides)
                        )
                    }
                ),
            )
        }
    )
    reordered = observed.model_copy(
        update={
            "components": dict(reversed(tuple(observed.components.items()))),
            "nets": dict(reversed(tuple(observed.nets.items()))),
            "component_symbols": dict(reversed(tuple(observed.component_symbols.items()))),
            "component_pin_numbers": dict(reversed(tuple(observed.component_pin_numbers.items()))),
            "pin_functions": dict(reversed(tuple(observed.pin_functions.items()))),
            "pin_electrical_types": dict(reversed(tuple(observed.pin_electrical_types.items()))),
        }
    )
    first = next(
        item
        for item in _report(observed, transformer_winding_map()).findings
        if item.rule_id == SHARED_NET_RULE
    )
    second = next(
        item
        for item in _report(reordered, reversed_map).findings
        if item.rule_id == SHARED_NET_RULE
    )

    assert (second.subject, second.fingerprint, second.evidence) == (
        first.subject,
        first.fingerprint,
        first.evidence,
    )


@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
def test_splitting_cross_side_net_clears_only_the_overlap_finding() -> None:
    observed = custom_transformer_netlist()
    split = observed.model_copy(
        update={
            "nets": {
                "PRI_A": ("T1.1",),
                "PRI_B": ("T1.2",),
                "SEC_A": ("T1.3",),
                "SEC_B": ("T1.4",),
            }
        }
    )

    report = _report(split, transformer_winding_map())

    assert report.status == "PASS"
    assert not {item.rule_id for item in report.findings} & {MAP_MISMATCH_RULE, SHARED_NET_RULE}


@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
def test_source_evidence_rejects_detached_or_mutated_shared_net() -> None:
    observed = custom_transformer_netlist()
    requirement = transformer_winding_map().requirements[0]
    overlap = evaluate_transformer_winding_map_entry(requirement, observed).overlaps[0]
    with pytest.raises(ValueError, match="match its native source"):
        TransformerWindingMapFindingEvidence(
            observed=observed.model_copy(update={"nets": {"NO_LONGER_SHARED": ("T1.1",)}}),
            winding_map=transformer_winding_map(),
            requirement_id=requirement.id,
            overlap=overlap,
        )
    with pytest.raises(ValueError, match="match its native source"):
        TransformerWindingMapFindingEvidence(
            observed=observed,
            winding_map=transformer_winding_map(),
            requirement_id=requirement.id,
            overlap=replace(overlap, net="INVENTED"),
        )


@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
def test_winding_map_rejects_duplicate_pin_groups_and_builtin_symbol() -> None:
    requirement = transformer_winding_map().requirements[0]
    primary, secondary = requirement.sides
    duplicate = secondary.model_dump(mode="python")
    duplicate["pins"] = (*secondary.pins, primary.pins[0])
    with pytest.raises(ValidationError, match="only one mapped side"):
        TransformerWindingMapRequirement.model_validate(
            {**requirement.model_dump(mode="python"), "sides": (primary, duplicate)}
        )
    with pytest.raises(ValidationError, match="already covered"):
        TransformerWindingMapRequirement.model_validate(
            {**requirement.model_dump(mode="python"), "expected_symbol": "Transformer:TRANSF1"}
        )


@pytest.mark.design_lint_rule(rule_id=MAP_MISMATCH_RULE)
@pytest.mark.parametrize("fault", ("repeated", "no-connect", "duplicate-inventory"))
def test_unreliable_winding_pin_cannot_establish_cross_side_overlap(fault: str) -> None:
    observed = custom_transformer_netlist()
    if fault == "repeated":
        observed = observed.model_copy(
            update={"nets": {**observed.nets, "CROSS_SIDE": (*observed.nets["CROSS_SIDE"], "T1.1")}}
        )
    elif fault == "no-connect":
        observed = observed.model_copy(
            update={"pin_electrical_types": {**observed.pin_electrical_types, "T1.1": "no_connect"}}
        )
    else:
        observed = observed.model_copy(
            update={
                "component_pin_numbers": {
                    **observed.component_pin_numbers,
                    "t1": ("1", "2", "3", "4"),
                }
            }
        )
    report = _report(observed, transformer_winding_map())
    assert MAP_MISMATCH_RULE in {item.rule_id for item in report.findings}
    assert SHARED_NET_RULE not in {item.rule_id for item in report.findings}


@pytest.mark.design_lint_rule(rule_id=SHARED_NET_RULE)
def test_transformer_projection_revalidates_retained_native_source() -> None:
    from kicad_tooling.hwrepo.design_lint_component_transformer_map_candidate_evidence import (
        project_transformer_winding_map_evidence,
    )

    observed = custom_transformer_netlist()
    mapping = transformer_winding_map()
    requirement = mapping.requirements[0]
    overlap = evaluate_transformer_winding_map_entry(requirement, observed).overlaps[0]
    source = TransformerWindingMapFindingEvidence(
        observed=observed, winding_map=mapping, requirement_id=requirement.id, overlap=overlap
    )
    object.__setattr__(source, "observed", custom_transformer_netlist(shared_net=False))
    with pytest.raises(ValueError, match="native source"):
        project_transformer_winding_map_evidence(source)
