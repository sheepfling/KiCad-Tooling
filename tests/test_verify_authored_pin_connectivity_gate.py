"""Run project-authored pin relationships through electrical verification."""

from __future__ import annotations

import shutil
from pathlib import Path
from unittest.mock import patch

import pytest

from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable
from kicad_tooling.hwrepo.connector_coverage_models import (
    ConnectorReviewsDocument,
)
from kicad_tooling.hwrepo.contracts import read_model, write_model
from kicad_tooling.hwrepo.doctor_models import EnvironmentCheck, TemplateDoctorReport
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.interface_catalog_models import InterfacesCatalog
from kicad_tooling.hwrepo.models import (
    DesignLintRuleOverride,
    ProjectManifest,
    ProjectTestContract,
)
from kicad_tooling.hwrepo.native_project_check_models import NativeProjectCheckRequest
from kicad_tooling.hwrepo.pin_connectivity_models import (
    PinConnectivityAnalysis,
    PinRelationshipRule,
)
from kicad_tooling.verify import verify
from tests.electrical_contract_consistency_support import (
    electrical_analysis_contract,
    pin_connectivity_requirement,
    pin_relationship_rule,
)
from tests.verify_design_lint_support import (
    clear_connectivity_expectations,
    connector_lint_policy,
    create_connector_lint_project,
    synthetic_connector_native,
)

pytestmark = [
    pytest.mark.template_checkout,
    pytest.mark.design_lint,
    pytest.mark.connector_lint,
    pytest.mark.return_path_lint,
]

CONTRACT_PATH = Path("examples/projects/controller/tests/contract.json")
ELECTRICAL_PATH = Path("examples/projects/controller/electrical.json")
RETURN_PINS = tuple(f"J{reference}.{pin}" for reference in range(1, 5) for pin in (7, 9))
FIXTURES = Path(__file__).parent / "fixtures/design_lint/authored-pin-connectivity-gate"


@pytest.fixture
def authored_return_project(tmp_path: Path) -> Path:
    root = create_connector_lint_project(tmp_path / "repository")
    base_policy = connector_lint_policy()
    policy = base_policy.model_copy(
        update={
            "rules": (
                *base_policy.rules,
                DesignLintRuleOverride(
                    rule_id="connector.repeated_pin_function",
                    mode="off",
                    reason="The regression isolates an authored electrical contract.",
                ),
                DesignLintRuleOverride(
                    rule_id="net.numbered_returns",
                    mode="off",
                    reason="The regression does not evaluate label-family heuristics.",
                ),
                DesignLintRuleOverride(
                    rule_id="protection.unreviewed_interface_pin",
                    mode="off",
                    reason="The regression does not evaluate external protection coverage.",
                ),
            )
        }
    )
    clear_connectivity_expectations(root, design_lint=policy)
    test_contract = read_model(root / CONTRACT_PATH, ProjectTestContract)
    write_model(
        root / CONTRACT_PATH,
        test_contract.model_copy(update={"electrical": "electrical.json"}),
    )
    interface_catalog = read_model(FIXTURES / "interfaces.json", InterfacesCatalog)
    connector_reviews = read_model(FIXTURES / "connector-reviews.json", ConnectorReviewsDocument)
    shutil.copyfile(FIXTURES / "interfaces.json", root / "catalog/interfaces.json")
    manifest_path = root / "examples/projects/controller/project.json"
    manifest = read_model(manifest_path, ProjectManifest)
    write_model(
        manifest_path,
        manifest.model_copy(
            update={
                "interfaces": tuple(interface.id for interface in interface_catalog.interfaces),
                "connector_reviews": connector_reviews.connector_reviews,
                "connector_inventory_review": connector_reviews.inventory_review,
            }
        ),
    )
    return root


def _write_electrical_requirement(
    root: Path,
    *,
    topology: str,
) -> str:
    if topology == "common_net":
        rules = (
            pin_relationship_rule(
                "all-ports-common-return",
                "common_net",
                RETURN_PINS,
                net="0V PWM",
            ),
        )
    elif topology == "separate_nets":
        rules = tuple(
            pin_relationship_rule(
                f"port-{index}-local-return",
                "common_net",
                (f"J{index}.7", f"J{index}.9"),
                net=f"0V PWM {index}",
            )
            for index in range(1, 5)
        ) + (
            pin_relationship_rule(
                "ports-remain-isolated",
                "separate_nets",
                tuple(f"J{index}.7" for index in range(1, 5)),
            ),
        )
    else:
        raise ValueError(f"unsupported return topology: {topology}")

    electrical = electrical_analysis_contract(
        grounding=AnalysisNotApplicable(
            mode="not_applicable",
            reason="The synthetic fixture tests only the authored pin relationship.",
        ),
        pin_connectivity=pin_connectivity_requirement(*rules),
        pcb_return_paths=AnalysisNotApplicable(
            mode="not_applicable",
            reason="No PCB copper evidence is in scope for this schematic contract fixture.",
        ),
        test_access=AnalysisNotApplicable(
            mode="not_applicable",
            reason="Test access is outside this synthetic contract fixture.",
        ),
    ).model_copy(update={"project_id": "controller"})
    write_model(root / ELECTRICAL_PATH, electrical)
    return digest(root / ELECTRICAL_PATH)


def _verify_return_project(root: Path, scenario: str):
    def run_native(project_root: Path, request: NativeProjectCheckRequest):
        return synthetic_connector_native(
            project_root,
            request.output,
            request.cli,
            request.project_ids or ("controller",),
            scenario=scenario,
        )

    readiness = TemplateDoctorReport(
        native_requested=True,
        electrical_requested=True,
        status="PASS",
        checks=(
            EnvironmentCheck(
                id="native-runner",
                required=True,
                expected="synthetic local runner",
                observed="local",
                status="PASS",
                next_action="Synthetic native evidence is ready.",
            ),
        ),
    )
    with (
        patch("kicad_tooling.hwrepo.project_verification.doctor", return_value=readiness),
        patch(
            "kicad_tooling.hwrepo.project_verification.run_native_project_check",
            side_effect=run_native,
        ),
    ):
        return verify(root, "controller", depth="electrical", runner="local")


def test_common_return_contract_blocks_split_db9_returns_and_accepts_shared_control(
    authored_return_project: Path,
) -> None:
    expected_contract_digest = _write_electrical_requirement(
        authored_return_project,
        topology="common_net",
    )

    split = _verify_return_project(authored_return_project, "four-port-db9-pwm-fault")
    assert split.status == "FAIL", split.error
    assert split.electrical is not None
    assert split.electrical.status == "FAIL"
    check = next(
        check
        for check in split.electrical.checks
        if check.id == "pin-connectivity/all-ports-common-return"
    )
    assert check.status == "FAIL"
    assert "J1.7" in check.detail and "J4.9" in check.detail
    assert split.electrical.input_sha256[ELECTRICAL_PATH.as_posix()] == expected_contract_digest

    common = _verify_return_project(authored_return_project, "four-port-db9-pwm-control")
    assert common.status == "PASS", common.error
    assert common.electrical is not None
    assert common.electrical.status == "PASS"
    common_rule = next(
        check
        for check in common.electrical.checks
        if check.id == "pin-connectivity/all-ports-common-return"
    )
    assert common_rule.status == "PASS"


def test_isolated_return_contract_accepts_split_db9_returns_and_rejects_shared_control(
    authored_return_project: Path,
) -> None:
    _write_electrical_requirement(authored_return_project, topology="separate_nets")

    split = _verify_return_project(authored_return_project, "four-port-db9-pwm-fault")
    assert split.status == "PASS", split.error
    assert split.electrical is not None
    assert split.electrical.status == "PASS"
    topology_checks = tuple(
        check for check in split.electrical.checks if check.id.startswith("pin-connectivity/")
    )
    assert len(topology_checks) == 5
    assert all(check.status == "PASS" for check in topology_checks)

    common = _verify_return_project(authored_return_project, "four-port-db9-pwm-control")
    assert common.status == "FAIL", common.error
    assert common.electrical is not None
    assert common.electrical.status == "FAIL"
    isolation = next(
        check
        for check in common.electrical.checks
        if check.id == "pin-connectivity/ports-remain-isolated"
    )
    assert isolation.status == "FAIL"


def test_allowed_rails_are_enforced_by_project_verification(authored_return_project: Path) -> None:
    # Reuse the synthetic four-port return assignments as distinct reviewed rails.
    rule = PinRelationshipRule(
        id="reviewed-rails",
        basis="Synthetic allowed return domains",
        topology="assigned",
        pins=("J1.7", "J2.7", "J3.7", "J4.7"),
        allowed_nets=("0V PWM 1", "0V PWM 2", "0V PWM 3", "0V PWM 4"),
        forbidden_nets=("0V PWM",),
    )
    from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract

    _write_electrical_requirement(authored_return_project, topology="common_net")
    path = authored_return_project / ELECTRICAL_PATH
    contract = read_model(path, ElectricalAnalysisContract)
    write_model(
        path,
        contract.model_copy(
            update={
                "pin_connectivity": PinConnectivityAnalysis(
                    basis="Synthetic rail review", rules=(rule,)
                )
            }
        ),
    )
    split = _verify_return_project(authored_return_project, "four-port-db9-pwm-fault")
    assert split.electrical is not None, split.error
    check = next(c for c in split.electrical.checks if c.id == "pin-connectivity/reviewed-rails")
    assert check.status == "PASS"
    shared = _verify_return_project(authored_return_project, "four-port-db9-pwm-control")
    assert shared.electrical is not None, shared.error
    check = next(c for c in shared.electrical.checks if c.id == "pin-connectivity/reviewed-rails")
    assert check.status == "FAIL"
    assert "forbidden net" in check.detail


def test_fitted_peer_requirement_reaches_project_verification(
    authored_return_project: Path,
) -> None:
    from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract

    _write_electrical_requirement(authored_return_project, topology="common_net")
    path = authored_return_project / ELECTRICAL_PATH
    contract = read_model(path, ElectricalAnalysisContract)
    rule = PinRelationshipRule(
        id="external-return-peer",
        basis="Synthetic return must reach another fitted component",
        topology="assigned",
        pins=("J1.7",),
        minimum_peer_components=1,
    )
    write_model(
        path,
        contract.model_copy(
            update={"pin_connectivity": PinConnectivityAnalysis(basis="Synthetic", rules=(rule,))}
        ),
    )
    split = _verify_return_project(authored_return_project, "four-port-db9-pwm-fault")
    assert split.electrical is not None, split.error
    check = next(
        c for c in split.electrical.checks if c.id == "pin-connectivity/external-return-peer"
    )
    assert check.status == "FAIL" and "insufficient peers" in check.detail
    shared = _verify_return_project(authored_return_project, "four-port-db9-pwm-control")
    assert shared.electrical is not None, shared.error
    check = next(
        c for c in shared.electrical.checks if c.id == "pin-connectivity/external-return-peer"
    )
    assert check.status == "PASS"


def test_exact_peer_pin_reaches_project_verification(authored_return_project: Path) -> None:
    from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract

    _write_electrical_requirement(authored_return_project, topology="common_net")
    path = authored_return_project / ELECTRICAL_PATH
    contract = read_model(path, ElectricalAnalysisContract)
    rule = PinRelationshipRule(
        id="reviewed-peer-pin",
        basis="Synthetic approved peer contact",
        topology="assigned",
        pins=("J1.7",),
        minimum_peer_components=1,
        peer_pins=("J2.7",),
    )
    write_model(
        path,
        contract.model_copy(
            update={"pin_connectivity": PinConnectivityAnalysis(basis="Synthetic", rules=(rule,))}
        ),
    )
    split = _verify_return_project(authored_return_project, "four-port-db9-pwm-fault")
    assert split.electrical is not None, split.error
    check = next(c for c in split.electrical.checks if c.id == "pin-connectivity/reviewed-peer-pin")
    assert check.status == "FAIL" and "J2.7" in check.detail
    shared = _verify_return_project(authored_return_project, "four-port-db9-pwm-control")
    assert shared.electrical is not None, shared.error
    check = next(
        c for c in shared.electrical.checks if c.id == "pin-connectivity/reviewed-peer-pin"
    )
    assert check.status == "PASS"


def test_required_peer_pins_reach_project_verification(authored_return_project: Path) -> None:
    from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract

    _write_electrical_requirement(authored_return_project, topology="common_net")
    path = authored_return_project / ELECTRICAL_PATH
    contract = read_model(path, ElectricalAnalysisContract)
    rule = PinRelationshipRule(
        id="required-peer",
        basis="Synthetic required shared return",
        topology="common_net",
        pins=("J1.7", "J2.7"),
        required_peer_pins=("J3.7", "J4.7"),
    )
    write_model(
        path,
        contract.model_copy(
            update={"pin_connectivity": PinConnectivityAnalysis(basis="Synthetic", rules=(rule,))}
        ),
    )
    for scenario, expected in (
        ("four-port-db9-pwm-fault", "FAIL"),
        ("four-port-db9-pwm-control", "PASS"),
    ):
        report = _verify_return_project(authored_return_project, scenario)
        assert report.electrical is not None, report.error
        check = next(
            c for c in report.electrical.checks if c.id == "pin-connectivity/required-peer"
        )
        assert check.status == expected
