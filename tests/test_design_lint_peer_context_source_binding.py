"""Keep authored peer maps bound to the electrical contract selected for lint."""

from __future__ import annotations

import ast
from dataclasses import replace

import pytest

from kicad_tooling.hwrepo.contract_coach_models import ContractCoachReport
from kicad_tooling.hwrepo.design_lint_component_coverage import ComponentMapCoverageInputs
from kicad_tooling.hwrepo.design_lint_evaluation_candidates import scan_evaluation_candidates
from kicad_tooling.hwrepo.design_lint_evaluation_preparation import prepare_evaluation
from kicad_tooling.hwrepo.design_lint_evaluation_report_inputs import evaluation_report_input
from kicad_tooling.hwrepo.design_lint_evaluation_types import (
    DesignLintEvaluationPreparation,
    DesignLintEvaluationRequest,
)
from kicad_tooling.hwrepo.design_lint_evaluator import evaluate_request
from kicad_tooling.hwrepo.design_lint_finding_disposition import resolve_finding_dispositions
from kicad_tooling.hwrepo.design_lint_peer_evaluation import PeerDesignLintScanInputs
from kicad_tooling.hwrepo.design_lint_policy_models import DesignLintPolicy
from kicad_tooling.hwrepo.digital_peer_voltage_models import (
    DigitalPeerVoltageAnalysis,
    DigitalPeerVoltageRuleCoverage,
)
from kicad_tooling.hwrepo.digital_peer_voltage_types import DigitalPeerVoltageLintContext
from kicad_tooling.hwrepo.electrical_contract_peer_context_binding import (
    ElectricalContractPeerContextBindingRequest,
    bind_electrical_contract_peer_contexts,
)
from kicad_tooling.hwrepo.electrical_contract_source_binding import (
    ElectricalContractSourceIdentity,
)
from kicad_tooling.hwrepo.netlist_contract_models import NetlistContract
from kicad_tooling.hwrepo.rs485_models import Rs485Analysis
from kicad_tooling.hwrepo.rs485_peer_reference_types import Rs485PeerReferenceContext
from kicad_tooling.hwrepo.serial_participants import SerialPeerRosterContext
from kicad_tooling.hwrepo.serial_peer_models import SerialPeerAnalysis
from kicad_tooling.hwrepo.spi_models import SpiAnalysis
from kicad_tooling.hwrepo.spi_participants import SpiRosterContext
from kicad_tooling.hwrepo.usb_c_models import UsbCAnalysis
from kicad_tooling.hwrepo.usb_c_ports import (
    UsbCPortRosterContext,
    UsbCPortRosterSourceIdentity,
)
from tests.lint_architecture_support import IMPLEMENTATION_MAX_LINES, REPO_ROOT, line_count

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.architecture]

_CURRENT_PATH = "contracts/electrical.json"
_CURRENT_SHA256 = "a" * 64
_STALE_SHA256 = "b" * 64
_CURRENT_SOURCE = ElectricalContractSourceIdentity(
    path=_CURRENT_PATH,
    sha256=_CURRENT_SHA256,
)


def _contexts(
    *,
    path: str = _CURRENT_PATH,
    sha256: str = _CURRENT_SHA256,
) -> tuple[SpiRosterContext, UsbCPortRosterContext, PeerDesignLintScanInputs]:
    """Build the five typed peer contexts carried by one contract inspection."""
    spi_roster = SpiRosterContext(
        state="required",
        analysis=SpiAnalysis.model_construct(),
        source_identity=ElectricalContractSourceIdentity(path=path, sha256=sha256),
    )
    usb_roster = UsbCPortRosterContext(
        state="required",
        analysis=UsbCAnalysis.model_construct(),
        source=UsbCPortRosterSourceIdentity(path=path, sha256=sha256),
    )
    peer_inputs = PeerDesignLintScanInputs(
        digital_peer_voltage_context=DigitalPeerVoltageLintContext(
            state="required",
            analysis=DigitalPeerVoltageAnalysis.model_construct(),
            source_identity=ElectricalContractSourceIdentity(path=path, sha256=sha256),
        ),
        serial_peer_roster=SerialPeerRosterContext(
            state="required",
            analysis=SerialPeerAnalysis.model_construct(),
            source_identity=ElectricalContractSourceIdentity(path=path, sha256=sha256),
        ),
        rs485_peer_reference_context=Rs485PeerReferenceContext(
            state="required",
            analysis=Rs485Analysis.model_construct(),
            source_identity=ElectricalContractSourceIdentity(path=path, sha256=sha256),
        ),
    )
    return spi_roster, usb_roster, peer_inputs


def _binding_request(
    *,
    path: str = _CURRENT_PATH,
    sha256: str = _CURRENT_SHA256,
    current_source: ElectricalContractSourceIdentity | None = _CURRENT_SOURCE,
) -> ElectricalContractPeerContextBindingRequest:
    spi_roster, usb_roster, peer_inputs = _contexts(path=path, sha256=sha256)
    return ElectricalContractPeerContextBindingRequest(
        current_source=current_source,
        spi_roster=spi_roster,
        usb_c_port_roster=usb_roster,
        peer_scan_inputs=peer_inputs,
    )


def _prepared_peer_evaluation() -> DesignLintEvaluationPreparation:
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="selected-project",
        observed=NetlistContract(components={}, nets={}),
        netlist_sha256="d" * 64,
    )
    result = prepare_evaluation(
        DesignLintEvaluationRequest(
            project_id=coach.project_id,
            coach=coach,
            policy=DesignLintPolicy(),
            component_map_coverage=ComponentMapCoverageInputs(),
        )
    )
    assert result.prepared is not None
    return result.prepared


def test_peer_contexts_with_exact_current_source_identity_are_admitted() -> None:
    request = _binding_request()

    result = bind_electrical_contract_peer_contexts(request)

    assert result.issues == ()
    assert result.spi_roster is request.spi_roster
    assert result.usb_c_port_roster is request.usb_c_port_roster
    assert result.peer_scan_inputs.digital_peer_voltage_context is (
        request.peer_scan_inputs.digital_peer_voltage_context
    )
    assert result.peer_scan_inputs.serial_peer_roster is request.peer_scan_inputs.serial_peer_roster
    assert result.peer_scan_inputs.rs485_peer_reference_context is (
        request.peer_scan_inputs.rs485_peer_reference_context
    )


def test_stale_peer_contexts_are_withheld_and_keep_their_source_receipts() -> None:
    request = _binding_request(sha256=_STALE_SHA256)

    result = bind_electrical_contract_peer_contexts(request)

    contexts = (
        result.spi_roster,
        result.usb_c_port_roster,
        result.peer_scan_inputs.serial_peer_roster,
        result.peer_scan_inputs.digital_peer_voltage_context,
        result.peer_scan_inputs.rs485_peer_reference_context,
    )
    assert len(result.issues) == 5
    assert all(context is not None for context in contexts)
    assert all(context.state == "pending" for context in contexts if context is not None)
    assert all(context.analysis is None for context in contexts if context is not None)
    assert all(_STALE_SHA256 in issue and _CURRENT_SHA256 in issue for issue in result.issues)
    assert all(_CURRENT_PATH in issue for issue in result.issues)
    assert result.spi_roster is not None
    assert result.spi_roster.source_identity == ElectricalContractSourceIdentity(
        path=_CURRENT_PATH,
        sha256=_STALE_SHA256,
    )
    assert result.usb_c_port_roster is not None
    assert result.usb_c_port_roster.source is not None
    assert result.usb_c_port_roster.source.sha256 == _STALE_SHA256
    assert result.peer_scan_inputs.serial_peer_roster is not None
    assert (
        result.peer_scan_inputs.serial_peer_roster.source_identity
        == ElectricalContractSourceIdentity(
            path=_CURRENT_PATH,
            sha256=_STALE_SHA256,
        )
    )
    assert result.peer_scan_inputs.digital_peer_voltage_context is not None
    assert result.peer_scan_inputs.digital_peer_voltage_context.source_identity == (
        ElectricalContractSourceIdentity(path=_CURRENT_PATH, sha256=_STALE_SHA256)
    )
    assert result.peer_scan_inputs.rs485_peer_reference_context is not None
    assert result.peer_scan_inputs.rs485_peer_reference_context.source_identity == (
        ElectricalContractSourceIdentity(path=_CURRENT_PATH, sha256=_STALE_SHA256)
    )


def test_unbound_active_context_is_blocked_but_unconfigured_context_is_ignored() -> None:
    active = bind_electrical_contract_peer_contexts(
        ElectricalContractPeerContextBindingRequest(
            current_source=_CURRENT_SOURCE,
            spi_roster=SpiRosterContext(
                state="required",
                analysis=SpiAnalysis.model_construct(),
            ),
        )
    )
    unconfigured = bind_electrical_contract_peer_contexts(
        ElectricalContractPeerContextBindingRequest(
            current_source=None,
            spi_roster=SpiRosterContext(state="not_configured"),
        )
    )

    assert active.issues and "observed path='<unbound>'" in active.issues[0]
    assert active.spi_roster is not None
    assert active.spi_roster.state == "pending"
    assert active.spi_roster.analysis is None
    assert unconfigured.issues == ()
    assert unconfigured.spi_roster == SpiRosterContext(state="not_configured")


def test_evaluation_blocks_stale_peer_contexts_with_a_refresh_action() -> None:
    spi_roster, usb_roster, peer_inputs = _contexts(sha256=_STALE_SHA256)
    coach = ContractCoachReport(
        status="READY_FOR_REVIEW",
        project_id="selected-project",
        source_hashes={"kicad/main.kicad_sch": "c" * 64},
        observed=NetlistContract(components={}, nets={}),
        netlist_sha256="d" * 64,
    )
    request = DesignLintEvaluationRequest(
        project_id="selected-project",
        coach=coach,
        policy=DesignLintPolicy(),
        component_map_coverage=ComponentMapCoverageInputs(),
        electrical_contract_source_identity=_CURRENT_SOURCE,
        spi_roster=spi_roster,
        usb_c_port_roster=usb_roster,
        peer_scan_inputs=peer_inputs,
    )

    report = evaluate_request(request)

    assert report.status == "BLOCKED"
    assert len(report.issues) == 5
    assert all(_CURRENT_PATH in issue for issue in report.issues)
    assert any("Reload each affected" in action for action in report.next_actions)
    assert report.rule_catalog is not None


def test_prepared_peer_candidate_context_cannot_drift_from_admitted_request() -> None:
    prepared = _prepared_peer_evaluation()
    detached_peer = replace(
        prepared.candidate_inputs.peer,
        serial_roster=SerialPeerRosterContext(state="pending"),
    )
    detached_candidates = replace(prepared.candidate_inputs, peer=detached_peer)
    assert detached_candidates.netlist_sha256 == prepared.request.coach.netlist_sha256

    with pytest.raises(
        ValueError, match="peer candidates must match admitted contexts and evidence"
    ):
        replace(prepared, candidate_inputs=detached_candidates)


def test_prepared_peer_evidence_must_match_the_request_netlist_source() -> None:
    prepared = _prepared_peer_evaluation()
    detached_evidence = replace(
        prepared.peer_evidence,
        netlist_sha256=_STALE_SHA256,
    )

    with pytest.raises(ValueError, match="Peer evidence must match the request's netlist source"):
        replace(prepared, peer_evidence=detached_evidence)


def test_prepared_peer_coverage_must_match_its_admitted_scan_projection() -> None:
    prepared = _prepared_peer_evaluation()
    assert prepared.peer_evidence.usb_peer_reference_coverage is not None
    detached_evidence = replace(
        prepared.peer_evidence,
        usb_peer_reference_coverage=None,
    )

    with pytest.raises(ValueError, match="USB peer coverage must match the admitted scan"):
        replace(prepared, peer_evidence=detached_evidence)


def test_prepared_peer_scan_must_match_the_admitted_netlist() -> None:
    prepared = _prepared_peer_evaluation()
    altered_scan = replace(
        prepared.peer_evidence.usb_peer_reference_scan,
        coverage=replace(
            prepared.peer_evidence.usb_peer_reference_scan.coverage,
            incomplete_group_count=1,
        ),
    )
    detached_evidence = replace(
        prepared.peer_evidence,
        usb_peer_reference_scan=altered_scan,
    )

    with pytest.raises(
        ValueError,
        match="Prepared peer scans must match the admitted netlist and contexts",
    ):
        replace(prepared, peer_evidence=detached_evidence)


def test_report_assembly_rejects_detached_peer_coverage_with_the_same_netlist_digest() -> None:
    prepared = _prepared_peer_evaluation()
    candidates = scan_evaluation_candidates(prepared)
    coverage = candidates.digital_peer_voltage_coverage[0]
    detached_coverage = DigitalPeerVoltageRuleCoverage.model_validate(
        {
            **coverage.model_dump(),
            "status": "NO_DIRECT_PEERS",
            "recognized_endpoint_count": 1,
            "assigned_endpoint_count": 1,
        }
    )
    detached_candidates = replace(
        candidates,
        digital_peer_voltage_coverage=(
            detached_coverage,
            *candidates.digital_peer_voltage_coverage[1:],
        ),
    )
    disposition = resolve_finding_dispositions(prepared, detached_candidates)
    assert disposition.issue is None

    with pytest.raises(ValueError, match="Digital peer coverage must match the admitted scan"):
        evaluation_report_input(prepared, detached_candidates, disposition)


def test_peer_context_binding_owner_is_a_guarded_preparation_boundary() -> None:
    owner = REPO_ROOT / "kicad_tooling/hwrepo/electrical_contract_peer_context_binding.py"
    preparation = REPO_ROOT / "kicad_tooling/hwrepo/design_lint_evaluation_preparation.py"
    assert line_count(owner) < IMPLEMENTATION_MAX_LINES

    preparation_tree = ast.parse(preparation.read_text(encoding="utf-8"))
    imports_binding = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "electrical_contract_peer_context_binding"
        and any(alias.name == "bind_electrical_contract_peer_contexts" for alias in node.names)
        for node in preparation_tree.body
    )
    calls_binding = [
        node
        for node in ast.walk(preparation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "bind_electrical_contract_peer_contexts"
    ]
    binding_requests = [
        node
        for node in ast.walk(preparation_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "ElectricalContractPeerContextBindingRequest"
    ]

    assert imports_binding
    assert len(calls_binding) == 1
    assert len(binding_requests) == 1
    assert {keyword.arg for keyword in binding_requests[0].keywords if keyword.arg is not None} == {
        "current_source",
        "spi_roster",
        "usb_c_port_roster",
        "peer_scan_inputs",
    }
