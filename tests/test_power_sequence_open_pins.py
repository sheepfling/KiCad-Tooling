"""Mapped sequencing must reject contradictory native pin evidence."""

from __future__ import annotations

import hashlib

import pytest

from kicad_tooling.hwrepo.power_sequence_models import PowerSequenceMap, power_sequence_map_sha256
from kicad_tooling.hwrepo.power_sequences import (
    power_sequence_mismatches,
    power_sequence_observed_enable_cycles,
)
from tests.power_sequence_support import (
    RULE_ID,
    lint_report,
    power_sequence_map,
    power_sequence_netlist,
    power_sequence_output_cycle_map,
    power_sequence_output_cycle_netlist,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("pin", ("U1.2", "U1.3", "U2.1"))
def test_explicitly_open_mapped_endpoint_cannot_satisfy_sequence(pin: str) -> None:
    observed = power_sequence_netlist()
    sequence = power_sequence_map()
    contradictory = observed.model_copy(update={"unconnected_nets": {"open": (pin.lower(),)}})
    assert not power_sequence_mismatches(sequence, observed)
    mismatches = power_sequence_mismatches(sequence, contradictory)
    assert len(mismatches) == 1
    assert f"{pin} is explicitly unconnected in native evidence" in mismatches[0].issues
    report = lint_report(contradictory, sequence)
    finding = next(item for item in report.findings if item.rule_id == RULE_ID)
    assert mismatches[0].issues[0] in finding.evidence["issues"]


def test_open_mapped_endpoint_cannot_establish_observed_cycle() -> None:
    sequence = power_sequence_output_cycle_map(cycle=True)
    observed = power_sequence_output_cycle_netlist(cycle=True)
    assert power_sequence_observed_enable_cycles(sequence, observed)
    contradictory = observed.model_copy(update={"unconnected_nets": {"open": ("U2.1",)}})
    assert not power_sequence_observed_enable_cycles(sequence, contradictory)
    assert power_sequence_mismatches(sequence, contradictory)


@pytest.mark.parametrize("fault", ("repeated", "no-connect", "other-net"))
def test_contradictory_native_assignments_cannot_establish_sequence(fault: str) -> None:
    observed = power_sequence_netlist()
    sequence = power_sequence_map()
    if fault == "repeated":
        updates = {"nets": {**observed.nets, "CONTROL_ON": ("U1.1", "U1.1")}}
    elif fault == "no-connect":
        updates = {"pin_electrical_types": {"U1.1": "no_connect"}}
    else:
        updates = {"nets": {**observed.nets, "OTHER": ("U1.1",)}}
    assert not power_sequence_mismatches(sequence, observed)
    assert power_sequence_mismatches(sequence, observed.model_copy(update=updates))


@pytest.mark.parametrize("fault", ("spelling", "duplicate-inventory"))
def test_ambiguous_native_endpoint_cannot_satisfy_sequence(fault: str) -> None:
    observed = power_sequence_netlist()
    sequence = power_sequence_map()
    if fault == "spelling":
        changed = observed.model_copy(update={"pin_functions": {"u1.3": "PG", "U1.3": "PG"}})
        expected = "U1.3 has conflicting native reference spellings"
    else:
        changed = observed.model_copy(
            update={
                "component_pin_numbers": {
                    **observed.component_pin_numbers,
                    "U1": ("1", "2", "3", "3"),
                }
            }
        )
        expected = "U1 native pin inventory contains duplicate numbers"
    assert not power_sequence_mismatches(sequence, observed)
    mismatches = power_sequence_mismatches(sequence, changed)
    assert any(expected in mismatch.issues for mismatch in mismatches)
    assert any(
        expected in item.evidence["issues"]
        for item in lint_report(changed, sequence).findings
        if item.rule_id == RULE_ID
    )


@pytest.mark.parametrize("fault", ("function", "electrical-type", "missing"))
def test_authored_native_endpoint_metadata_is_checked(fault: str) -> None:
    data = power_sequence_map().model_dump()
    data["stages"][0]["power_good"].update(native_function="PG", native_electrical_type="output")
    sequence = PowerSequenceMap.model_validate(data)
    observed = power_sequence_netlist().model_copy(
        update={"pin_functions": {"U1.3": "PG"}, "pin_electrical_types": {"U1.3": "output"}}
    )
    assert not power_sequence_mismatches(sequence, observed)
    if fault == "function":
        changed = observed.model_copy(update={"pin_functions": {"U1.3": "FAULT"}})
        expected = "native function is FAULT"
    elif fault == "electrical-type":
        changed = observed.model_copy(update={"pin_electrical_types": {"U1.3": "input"}})
        expected = "native electrical type is input"
    else:
        changed = observed.model_copy(update={"pin_functions": {}})
        expected = "native function is <unknown>"
    assert any(
        expected in issue
        for mismatch in power_sequence_mismatches(sequence, changed)
        for issue in mismatch.issues
    )


def test_optional_metadata_preserves_legacy_map_digest() -> None:
    sequence = power_sequence_map()
    legacy = sequence.model_dump_json(
        exclude={
            "stages": {
                "__all__": {
                    role: {"native_function", "native_electrical_type"}
                    for role in ("output", "power_good", "enable")
                }
            }
        }
    )
    assert power_sequence_map_sha256(sequence) == hashlib.sha256(legacy.encode()).hexdigest()
    data = sequence.model_dump()
    data["stages"][0]["output"]["native_function"] = "OUT"
    assert power_sequence_map_sha256(
        PowerSequenceMap.model_validate(data)
    ) != power_sequence_map_sha256(sequence)


@pytest.mark.parametrize("reverse", (False, True))
def test_out_of_inventory_native_pin_cannot_prove_sequence(reverse: bool) -> None:
    observed = power_sequence_netlist()
    nets = {**observed.nets, "OTHER": ("U2.99",)}
    if reverse:
        nets = dict(reversed(tuple(nets.items())))
    changed = observed.model_copy(update={"nets": nets})
    sequence = power_sequence_map()
    assert not power_sequence_mismatches(sequence, observed)
    mismatches = power_sequence_mismatches(sequence, changed)
    assert any(
        "native assignment is ambiguous or unverified" in issue
        for mismatch in mismatches
        for issue in mismatch.issues
    )
    assert any(
        "native assignment is ambiguous or unverified" in issue
        for item in lint_report(changed, sequence).findings
        if item.rule_id == RULE_ID
        for issue in item.evidence["issues"]
    )


def test_exact_distinct_native_rails_remain_distinct() -> None:
    observed = power_sequence_netlist()
    changed = observed.model_copy(update={"nets": {**observed.nets, "good_a": ("U2.3",)}})
    assert not power_sequence_mismatches(power_sequence_map(), changed)
