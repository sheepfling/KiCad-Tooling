"""Exact product terminal joins against current, project-scoped PCB evidence."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import get_type_hints

from kicad_tooling.hwrepo import product_harness_observations as observations
from kicad_tooling.hwrepo.analysis_state_models import AnalysisNotApplicable, AnalysisPending
from kicad_tooling.hwrepo.contracts import read_model
from kicad_tooling.hwrepo.discovery import load_registry_snapshot
from kicad_tooling.hwrepo.electrical_analysis_contract_models import ElectricalAnalysisContract
from kicad_tooling.hwrepo.electrical_report_models import ElectricalAnalysisReport
from kicad_tooling.hwrepo.electrical_view_evidence import ElectricalViewEvidence
from kicad_tooling.hwrepo.evidence import digest
from kicad_tooling.hwrepo.pcb_connectivity_evidence import (
    PcbConnectivityEvidence,
)
from kicad_tooling.hwrepo.pcb_connectivity_observations import PcbPadConnectivityObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_connectivity_status import PcbConnectivityEvidenceStatus
from kicad_tooling.hwrepo.product_models import ConnectionKind, ProductRecord
from kicad_tooling.hwrepo.product_visual_models import ProductProjectIdentity, ProductVisualInstance
from tests.mcp_parity_support import parity_workspace

PRODUCT = "status-indicator-system"
SOURCE = Path("examples/products/status-indicator-system/product.json")
UNO = "arduino-uno-status-led"
PI = "raspberry-pi-status-led"


def test_receipt_context_keeps_native_status_contract() -> None:
    hints = get_type_hints(observations._ReceiptContext)

    assert hints["native_status"] == PcbConnectivityEvidenceStatus | None


def _pad(reference: str, net: str | None) -> PcbPadConnectivityObservation:
    return PcbPadConnectivityObservation(
        pad=reference,
        net=net,
        footprint="StatusLED:Header_1x02",
        dnp=False,
        connected_pads=(reference,),
        connected_zones=(),
        connected_islands=(),
    )


def _install_receipts(
    monkeypatch,
    root: Path,
    project_nets: dict[str, tuple[str | None, str | None]],
    *,
    missing_pads: frozenset[str] = frozenset(),
) -> dict[str, Path]:
    evidence_by_project: dict[str, ElectricalViewEvidence] = {}
    connectivity_by_project: dict[str, PcbConnectivityEvidence] = {}
    receipts: dict[str, Path] = {}
    for index, (project_id, nets) in enumerate(project_nets.items(), start=1):
        receipt = root / "build/electrical" / project_id
        receipt.mkdir(parents=True)
        report_path = receipt / "electrical.json"
        report_path.write_text("{}\n", encoding="utf-8")
        requirements_path = receipt / "requirements.json"
        requirements_path.write_text("{}\n", encoding="utf-8")
        snapshot_path = receipt / "pcb-connectivity/snapshot.json"
        snapshot_path.parent.mkdir()
        snapshot_path.write_text("synthetic snapshot bytes\n", encoding="utf-8")
        command_path = snapshot_path.parent / "native.command.json"
        command_path.write_text("synthetic command bytes\n", encoding="utf-8")
        probe_path = snapshot_path.parent / "native_pcb_probe.py"
        probe_path.write_text("synthetic probe bytes\n", encoding="utf-8")
        snapshot = PcbConnectivitySnapshot(
            schema_version="2",
            board_sha256=f"{index:064x}",
            kicad_version="10.0.5",
            image=f"registry.example.invalid/kicad:10.0.5@sha256:{index:064x}",
            probe_sha256=digest(probe_path),
            zones_refilled=True,
            pads=tuple(
                item
                for item in (_pad("J1.1", nets[0]), _pad("J1.2", nets[1]))
                if item.pad not in missing_pads
            ),
            net_ties=(),
            zones=(),
        )
        analysis = ElectricalAnalysisReport(
            project_id=project_id,
            status="PASS",
            run_directory=str(receipt),
            artifacts_sha256={"requirements.json": digest(requirements_path)},
            checks=(),
        )
        contract = ElectricalAnalysisContract(
            project_id=project_id,
            ngspice_version="47",
            grounding=AnalysisNotApplicable(
                mode="not_applicable",
                reason="Synthetic fixture does not evaluate grounding.",
            ),
            power=AnalysisPending(reason="Not evaluated by the synthetic fixture."),
            high_frequency=AnalysisPending(reason="Not evaluated by the synthetic fixture."),
        )
        evidence_by_project[project_id] = ElectricalViewEvidence(
            root=root,
            directory=receipt,
            report_path=report_path,
            analysis=analysis,
            report_sha256=digest(report_path),
            requirements_path=requirements_path,
            requirements_sha256=digest(requirements_path),
            contract=contract,
            observed=None,
            observed_sha256=None,
            native_sha256=None,
            source_status="CURRENT",
            current_source_sha256=None,
        )
        connectivity_by_project[project_id] = PcbConnectivityEvidence(
            snapshot=snapshot,
            snapshot_path=snapshot_path,
            probe_path=probe_path,
            command_path=command_path,
            snapshot_sha256=digest(snapshot_path),
            native_command_sha256=digest(command_path),
            probe_sha256=digest(probe_path),
            native_status="CURRENT",
            issues=(),
        )
        receipts[project_id] = receipt.relative_to(root)

    monkeypatch.setattr(
        observations,
        "load_electrical_view_evidence",
        lambda _root, receipt: evidence_by_project[receipt.name],
    )
    monkeypatch.setattr(
        observations,
        "load_pcb_connectivity_evidence",
        lambda evidence, _config: connectivity_by_project[evidence.analysis.project_id],
    )
    return receipts


def _instances() -> tuple[ProductVisualInstance, ...]:
    return (
        ProductVisualInstance(
            path="UNO",
            item="training-uno-indicator",
            quantity=1,
            kind="BUILT",
            population="INCLUDED",
            project_id=UNO,
        ),
        ProductVisualInstance(
            path="UNO.J1",
            parent="UNO",
            item="training-generic-header-1x02-2.54",
            quantity=1,
            kind="PART",
            population="INCLUDED",
        ),
        ProductVisualInstance(
            path="PI",
            item="training-pi-indicator",
            quantity=1,
            kind="BUILT",
            population="INCLUDED",
            project_id=PI,
        ),
        ProductVisualInstance(
            path="PI.J1",
            parent="PI",
            item="training-generic-header-1x02-2.54",
            quantity=1,
            kind="PART",
            population="INCLUDED",
        ),
        ProductVisualInstance(
            path="CABLE",
            item="training-cable-assembly",
            quantity=1,
            kind="PURCHASED",
            population="INCLUDED",
        ),
    )


def _capture(
    root: Path,
    product: ProductRecord,
    project_ids: set[str],
    receipts,
    variant_id: str = "STANDARD",
):
    registry = load_registry_snapshot(root).registry
    project_identities = tuple(
        ProductProjectIdentity(project_id=project_id, status="CURRENT")
        for project_id in sorted(project_ids)
    )
    variant = next(item for item in product.variants if item.id == variant_id)
    return observations.build_product_harness_observations(
        root,
        product,
        variant,
        _instances(),
        project_identities,
        project_ids,
        registry,
        receipts,
    )


def test_cross_project_harness_endpoints_keep_local_net_identity(
    monkeypatch, tmp_path: Path
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    product = read_model(root / SOURCE, ProductRecord)
    functional = next(item for item in product.connections if item.id == "C-STATUS-ROLE")
    cross_board_harness = functional.model_copy(
        update={"kind": ConnectionKind.ELECTRICAL, "harness": "H-STATUS"}
    )
    product = product.model_copy(
        update={
            "connections": tuple(
                cross_board_harness if item.id == functional.id else item
                for item in product.connections
            )
        }
    )
    receipts = _install_receipts(
        monkeypatch, root, {UNO: ("SYS_STATUS", "GND"), PI: ("SYS_STATUS", "GND")}
    )
    capture = _capture(root, product, {UNO, PI}, receipts)
    cross_endpoints = [item for item in capture.endpoints if item.connection_id == "C-STATUS-ROLE"]

    assert capture.observation_status == "CURRENT"
    assert [item.status for item in cross_endpoints] == ["OBSERVED", "OBSERVED"]
    assert {item.project_id for item in cross_endpoints} == {UNO, PI}
    assert {item.pad_reference for item in cross_endpoints} == {"J1.1"}
    assert {item.net for item in cross_endpoints} == {"SYS_STATUS"}
    assert len({item.project_id for item in cross_endpoints}) == 2
    assert all(item.snapshot_sha256 for item in cross_endpoints)
    assert any(item.status == "EXTERNAL" for item in capture.endpoints)
    capture.verify()

    uno_only = _capture(root, product, {UNO, PI}, receipts, variant_id="UNO_ONLY")
    assert not any(item.connection_id == "C-STATUS-ROLE" for item in uno_only.endpoints)
    assert {item.connection_id for item in uno_only.endpoints} == {"C-SIGNAL", "C-RETURN"}


def test_missing_and_ambiguous_authored_endpoints_remain_visible(
    monkeypatch, tmp_path: Path
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    product = read_model(root / SOURCE, ProductRecord)
    receipts = _install_receipts(monkeypatch, root, {UNO: ("SYS_STATUS", "GND")})

    missing_connection = product.connections[0].model_copy(update={"to_terminal": "MISSING"})
    missing_product = product.model_copy(
        update={
            "connections": (missing_connection, *product.connections[1:]),
        }
    )
    missing = _capture(root, missing_product, {UNO}, receipts)
    missing_endpoint = next(
        item
        for item in missing.endpoints
        if item.connection_id == missing_connection.id and item.endpoint == "to"
    )
    assert missing_endpoint.status == "MISSING_TERMINAL"

    signal = next(item for item in product.terminals if item.id == "T-UNO-SIGNAL")
    ambiguous_terminal = signal.model_copy(update={"instance": "UNO.U1.J1"})
    ambiguous_product = product.model_copy(
        update={
            "terminals": tuple(
                ambiguous_terminal if item.id == signal.id else item for item in product.terminals
            )
        }
    )
    ambiguous = _capture(root, ambiguous_product, {UNO}, receipts)
    ambiguous_endpoint = next(
        item
        for item in ambiguous.endpoints
        if item.connection_id == "C-SIGNAL" and item.endpoint == "from"
    )
    assert ambiguous_endpoint.status == "AMBIGUOUS"
    assert ambiguous_endpoint.pad_reference is None and ambiguous_endpoint.net is None


def test_no_receipt_and_stale_receipt_never_claim_an_observed_net(
    monkeypatch, tmp_path: Path
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    product = read_model(root / SOURCE, ProductRecord)
    no_receipt = _capture(root, product, {UNO}, {})
    uno_no_receipt = next(item for item in no_receipt.endpoints if item.project_id == UNO)
    assert uno_no_receipt.status == "NO_RECEIPT"
    assert uno_no_receipt.net is None

    receipts = _install_receipts(monkeypatch, root, {UNO: ("SYS_STATUS", "GND")})
    original = observations.load_electrical_view_evidence
    monkeypatch.setattr(
        observations,
        "load_electrical_view_evidence",
        lambda selected_root, receipt: replace(
            original(selected_root, receipt), source_status="STALE"
        ),
    )
    stale = _capture(root, product, {UNO}, receipts)
    uno_stale = next(item for item in stale.endpoints if item.project_id == UNO)
    assert uno_stale.status == "STALE"
    assert uno_stale.net is None


def test_missing_pad_and_unassigned_net_are_distinct_observations(
    monkeypatch, tmp_path: Path
) -> None:
    root, _, _ = parity_workspace(tmp_path)
    product = read_model(root / SOURCE, ProductRecord)
    receipts = _install_receipts(
        monkeypatch,
        root,
        {UNO: (None, "GND")},
        missing_pads=frozenset({"J1.2"}),
    )
    capture = _capture(root, product, {UNO}, receipts)

    signal = next(
        item
        for item in capture.endpoints
        if item.connection_id == "C-SIGNAL" and item.endpoint == "from"
    )
    returned = next(
        item
        for item in capture.endpoints
        if item.connection_id == "C-RETURN" and item.endpoint == "from"
    )
    assert signal.status == "NO_NET" and signal.pad_reference == "J1.1"
    assert returned.status == "PAD_MISSING" and returned.pad_reference == "J1.2"
