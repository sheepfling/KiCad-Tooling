"""Verify authored connector current groups through the electrical project gate."""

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
from tests.test_connector_contact_group_ratings import group
from tests.test_connector_contact_ratings import contact, netlist, requirement
from tests.test_connector_open_contact_checks import scenario
from tests.test_verify_authored_pin_connectivity_gate import (
    ELECTRICAL_PATH,
)
from tests.test_verify_authored_pin_connectivity_gate import (
    authored_return_project as authored_return_project_fixture,  # noqa: F401
)
from tests.verify_design_lint_support import synthetic_native_netlist

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.power_lint,
    pytest.mark.slow,
]


@pytest.mark.parametrize("current,expected", ((0.8, "PASS"), (0.81, "FAIL")))
def test_connector_group_reaches_electrical_verification(
    request: pytest.FixtureRequest,
    current: float,
    expected: str,
) -> None:
    root: Path = request.getfixturevalue("authored_return_project_fixture")
    test_contract_path = root / "examples/projects/controller/tests/contract.json"
    test_contract = read_model(test_contract_path, ProjectTestContract)
    write_model(test_contract_path, test_contract.model_copy(update={"design_lint": None}))
    spec = requirement(
        contacts=(
            contact(id="a", maximum_expected_current_a=0.8),
            contact(
                id="b",
                pin_number="2",
                expected_function="GND",
                expected_net="GND",
                maximum_expected_current_a=current,
            ),
        )
    )
    entry = spec.requirements[0].model_copy(update={"current_groups": (group(),)})
    spec = spec.model_copy(update={"requirements": (entry,)})
    na = AnalysisNotApplicable(mode="not_applicable", reason="Outside synthetic connector review.")
    contract = electrical_analysis_contract(
        grounding=na,
        pin_connectivity=None,
        connector_contact_ratings=spec,
        pcb_return_paths=na,
        test_access=na,
    ).model_copy(update={"project_id": "controller"})
    write_model(root / ELECTRICAL_PATH, contract)
    xml = contract_netlist_xml(netlist()).encode()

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
    assert result.electrical is not None, (
        result.error,
        result.design_lint.issues if result.design_lint else None,
        [(f.rule_id, f.mode, f.disposition) for f in result.design_lint.findings]
        if result.design_lint
        else None,
    )
    check = next(c for c in result.electrical.checks if c.id.endswith("/group-bank/utilization"))
    assert check.status == expected
    assert result.status == expected, result.error
    assert result.electrical.input_sha256[ELECTRICAL_PATH.as_posix()] == digest(
        root / ELECTRICAL_PATH
    )


@pytest.mark.parametrize("current,expected", ((0.8, "PASS"), (0.81, "FAIL")))
def test_single_open_scenario_reaches_electrical_verification(
    request: pytest.FixtureRequest, current: float, expected: str
) -> None:
    root: Path = request.getfixturevalue("authored_return_project_fixture")
    test_contract_path = root / "examples/projects/controller/tests/contract.json"
    test_contract = read_model(test_contract_path, ProjectTestContract)
    write_model(test_contract_path, test_contract.model_copy(update={"design_lint": None}))
    spec = requirement(
        contacts=(
            contact(id="a", maximum_expected_current_a=0.8),
            contact(
                id="b",
                pin_number="2",
                expected_function="GND",
                expected_net="VBUS",
                maximum_expected_current_a=0.8,
            ),
        )
    )
    limit = group().model_copy(
        update={
            "required_parallel_current_a": 1.4,
            "parallel_current_basis": "Synthetic parallel demand",
            "open_contact_scenarios": (scenario("a", "b", current),),
        }
    )
    entry = spec.requirements[0].model_copy(update={"current_groups": (limit,)})
    na = AnalysisNotApplicable(mode="not_applicable", reason="Outside synthetic connector review.")
    contract = electrical_analysis_contract(
        grounding=na,
        pin_connectivity=None,
        connector_contact_ratings=spec.model_copy(update={"requirements": (entry,)}),
        pcb_return_paths=na,
        test_access=na,
    ).model_copy(update={"project_id": "controller"})
    write_model(root / ELECTRICAL_PATH, contract)
    observed = netlist().model_copy(update={"nets": {"VBUS": ("J1.1", "J1.2")}})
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
    check = next(c for c in result.electrical.checks if c.id.endswith("/group-bank/open-a"))
    assert check.status == expected
    assert result.status == expected, result.error
    assert result.electrical.input_sha256[ELECTRICAL_PATH.as_posix()] == digest(
        root / ELECTRICAL_PATH
    )
