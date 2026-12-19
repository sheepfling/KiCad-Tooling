"""Exercise required series topology and voltage through project verification."""

from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.design_lint_report_models import DesignLintReport
from kicad_tooling.hwrepo.doctor_models import EnvironmentCheck, TemplateDoctorReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.project_models import ProjectTestContract
from kicad_tooling.verify import verify
from tests.electrical_contract_consistency_support import electrical_analysis_contract
from tests.electrical_parity_support import contract_netlist_xml
from tests.test_capacitor_dc_balancing import leakage_voltage_stack, short_resistor_stack
from tests.test_capacitor_series_sharing import (
    discharge_stack,
    initial_voltage_stack,
    series_netlist,
    series_spec,
    single_short_stack,
)
from tests.test_verify_authored_pin_connectivity_gate import ELECTRICAL_PATH
from tests.test_verify_authored_pin_connectivity_gate import (
    authored_return_project as authored_return_project_fixture,  # noqa: F401  # pyright: ignore[reportUnusedImport]
)
from tests.verify_design_lint_support import synthetic_native_netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.power_lint,
    pytest.mark.slow,
]


@pytest.mark.parametrize(
    "case,expected",
    (
        ("control", "PASS"),
        ("voltage", "FAIL"),
        ("branch", "FAIL"),
        ("leakage-control", "PASS"),
        ("leakage-fault", "FAIL"),
        ("short-control", "PASS"),
        ("short-fault", "FAIL"),
        ("resistor-short-control", "PASS"),
        ("resistor-short-fault", "FAIL"),
        ("initial-control", "PASS"),
        ("initial-fault", "FAIL"),
        ("discharge-control", "PASS"),
        ("discharge-fault", "FAIL"),
    ),
)
def test_series_stack_reaches_electrical_gate(
    request: pytest.FixtureRequest, case: str, expected: str
) -> None:
    root: Path = request.getfixturevalue("authored_return_project_fixture")
    test_path = root / "examples/projects/controller/tests/contract.json"
    test_contract = read_model(test_path, ProjectTestContract)
    write_model(test_path, test_contract.model_copy(update={"design_lint": None}))
    spec = series_spec(24 if case == "voltage" else 19.2)
    observed = series_netlist()
    if case in ("leakage-control", "leakage-fault"):
        spec, observed = leakage_voltage_stack(16.08 if case == "leakage-control" else 16.07)
    if case.startswith("short-"):
        spec, observed = single_short_stack(24 if case == "short-control" else 23)
    if case.startswith("resistor-short-"):
        spec, observed = short_resistor_stack(24 if case.endswith("control") else 23)
    if case.startswith("initial-"):
        spec, observed = initial_voltage_stack(21 if case.endswith("control") else 19)
    if case.startswith("discharge-"):
        spec, observed = discharge_stack(3 if case.endswith("control") else 2.6)
    na = AnalysisNotApplicable(mode="not_applicable", reason="Outside synthetic stack review.")
    contract = electrical_analysis_contract(
        grounding=na,
        pin_connectivity=None,
        component_voltage_ratings=spec,
        pcb_return_paths=na,
        test_access=na,
    ).model_copy(update={"project_id": "controller"})
    write_model(root / ELECTRICAL_PATH, contract)
    if case == "branch":
        observed = observed.model_copy(
            update={
                "components": {**observed.components, "R1": observed.components["C1"]},
                "component_symbols": {**observed.component_symbols, "R1": "Device:R"},
                "component_pin_numbers": {**observed.component_pin_numbers, "R1": ("1", "2")},
                "nets": {**observed.nets, "MID": ("C1.2", "C2.1", "R1.1"), "GND": ("C2.2", "R1.2")},
            }
        )
    xml = contract_netlist_xml(observed).encode()

    def run_native(project_root: Path, request: NativeProjectCheckRequest):
        return synthetic_native_netlist(
            project_root, request.output, request.cli, ("controller",), xml
        )

    readiness = TemplateDoctorReport(
        native_requested=True,
        electrical_requested=True,
        status="PASS",
        checks=(
            EnvironmentCheck(
                id="native-runner",
                required=True,
                expected="synthetic",
                observed="local",
                status="PASS",
                next_action="Ready.",
            ),
        ),
    )
    with (
        patch("kicad_tooling.hwrepo.project_verification.doctor", return_value=readiness),
        patch(
            "kicad_tooling.hwrepo.design_lint.inspect_request",
            return_value=DesignLintReport(status="PASS", project_id="controller"),
        ),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check",
            side_effect=run_native,
        ),
    ):
        result = verify(root, "controller", depth="electrical", runner="local")
    assert result.electrical is not None, result.error
    assert result.status == expected, result.error
    assert result.electrical.input_sha256[ELECTRICAL_PATH.as_posix()] == digest(
        root / ELECTRICAL_PATH
    )
    check_id = (
        "capacitor-series/stack/upper/discharge-reverse-voltage"
        if case.startswith("discharge-")
        else "capacitor-series/stack/upper/initial-voltage-bound"
        if case.startswith("initial-")
        else "capacitor-series/stack/upper/single-short-resistor-voltage"
        if case.startswith("resistor-short-")
        else "capacitor-series/stack/upper/single-short-voltage"
        if case.startswith("short-")
        else "capacitor-series/stack/upper/leakage-adjusted-resistor-voltage"
        if case.startswith("leakage-")
        else "capacitor-series/stack/topology"
        if case == "branch"
        else "capacitor-series/stack/upper/voltage"
    )
    assert next(c for c in result.electrical.checks if c.id == check_id).status == expected
