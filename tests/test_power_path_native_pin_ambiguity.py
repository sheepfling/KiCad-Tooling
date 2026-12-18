"""Mapped power paths reject ambiguous native pin evidence."""

import pytest

from kicad_tooling.hwrepo.power_paths import power_path_mismatches
from tests.design_lint_fixtures.power_paths import power_path_map, power_path_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.power_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="power.mapped_series_path_mismatch"),
]


@pytest.mark.parametrize("variant", ("repeated", "case", "metadata", "control"))
def test_mapped_native_pin_records_must_be_unambiguous(variant: str) -> None:
    observed = power_path_netlist()
    if variant in {"repeated", "case"}:
        extra = "FB1.1" if variant == "repeated" else "fb1.1"
        observed = observed.model_copy(
            update={"nets": {**observed.nets, "VIN": (*observed.nets["VIN"], extra)}}
        )
    elif variant == "metadata":
        observed = observed.model_copy(update={"pin_functions": {"fb1.1": "~"}})
    findings = power_path_mismatches(power_path_map(), observed)
    if variant == "control":
        assert not findings
    else:
        assert len(findings) == 1
        assert "FB1.1 native pin assignment is repeated or ambiguous" in findings[0].issues


@pytest.mark.parametrize("pin", ("J1.1", "FB1.2", "U1.3"))
def test_no_connect_native_type_cannot_satisfy_mapped_path(pin: str) -> None:
    observed = power_path_netlist().model_copy(update={"pin_electrical_types": {pin: "no_connect"}})
    findings = power_path_mismatches(power_path_map(), observed)
    assert len(findings) == 1
    assert f"{pin} native electrical type is no_connect" in findings[0].issues
