"""Synthetic absolute stopband gain limits for mapped RC filters."""

from decimal import Decimal
from fractions import Fraction

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate
from kicad_tooling.hwrepo.design_lint_text_report import text_report
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from kicad_tooling.hwrepo.rc_stopband import RcStopbandRequirement, rc_stopband_gain_squared_maximum
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


def _term() -> RcFilterTerminations:
    return RcFilterTerminations(
        source_minimum_ohms=0,
        source_maximum_ohms=100,
        load_minimum_ohms=100000,
        load_maximum_ohms=1000000,
        basis="Synthetic termination bounds",
    )


def _mapping(limit: float):
    mapping = rc_filter_map()
    (item,) = mapping.filters
    item = item.model_copy(
        update={
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic tolerances",
            "minimum_target_corner_hz": 1000,
            "maximum_target_corner_hz": 3000,
            "terminations": _term(),
            "stopband": RcStopbandRequirement(
                frequency_hz=10000,
                maximum_gain=limit,
                basis="Synthetic stopband limit",
            ),
        }
    )
    return mapping.model_copy(update={"filters": (item,)})


def test_gain_squared_uses_worst_case_bounds() -> None:
    result = rc_stopband_gain_squared_maximum(Decimal(1000), Decimal(100000), 1, 1, _term(), 10000)
    nominal = rc_stopband_gain_squared_maximum(Decimal(1000), Decimal(100000), 0, 0, _term(), 10000)
    assert Fraction(0) < nominal < result < Fraction(1)


@pytest.mark.parametrize(("limit", "status"), ((0.2, "COMPLETE"), (0.1, "OUT_OF_RANGE")))
def test_stopband_is_source_bound(limit: float, status: str) -> None:
    mapping = _mapping(limit)
    observed = rc_filter_netlist()
    (entry,) = scan_rc_filter_map(mapping, observed, "a" * 64).entries
    assert entry.status == status
    assert entry.calculated_stopband_gain_maximum == pytest.approx(0.160282775067, rel=0.001)
    report = evaluate(
        "synthetic",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic",
            observed=observed,
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(rc_filter_map=mapping),
    )
    if status == "OUT_OF_RANGE":
        finding = next(f for f in report.findings if f.rule_id == "filter.rc_corner_mismatch")
        assert finding.evidence["stopband_basis"] == ("Synthetic stopband limit",)
        assert "Stopband at 10000 Hz" in text_report(report)
        assert "Synthetic stopband limit" in text_report(report)


def test_stopband_requires_reviewed_bounds() -> None:
    item = _mapping(0.2).filters[0]
    with pytest.raises(ValidationError, match="stopband requires"):
        type(item).model_validate({**item.model_dump(), "terminations": None})


@pytest.mark.parametrize("gate", ("verify", "check_all"))
def test_stopband_reaches_project_gates(tmp_path, gate: str) -> None:
    from kicad_tooling.hwrepo.contracts import read_model, write_model
    from kicad_tooling.hwrepo.project_models import ProjectTestContract
    from tests.verify_component_peer_gate_support import (
        create_component_peer_lint_project,
        run_component_peer_lint_gate,
    )

    project = create_component_peer_lint_project(tmp_path / "repository")
    path = project / "examples/projects/controller/tests/contract.json"
    contract = read_model(path, ProjectTestContract)
    policy = (contract.design_lint or DesignLintPolicy()).model_copy(
        update={"rc_filter_map": _mapping(0.1)}
    )
    write_model(path, contract.model_copy(update={"design_lint": policy}))
    result = run_component_peer_lint_gate(
        project,
        rule_id="filter.rc_corner_mismatch",
        gate=gate,
        observed=rc_filter_netlist(),
        output_name=f"stopband-{gate}",
        require_peer_pin_coverage=False,
        preserve_contract_metadata=True,
    )
    finding = next(f for f in result.findings if f.rule_id == "filter.rc_corner_mismatch")
    assert finding.evidence["stopband_basis"] == ("Synthetic stopband limit",)
    assert result.rc_filter_coverage.netlist_sha256 == result.netlist_sha256
