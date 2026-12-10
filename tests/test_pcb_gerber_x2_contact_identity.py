"""Synthetic regressions for IPC-D-356 contact identity against X2 copper."""

from __future__ import annotations

from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_gerber_x2_errors import IncompleteGerberEvidence
from kicad_tooling.hwrepo.pcb_gerber_x2_ipc356 import read_ipc356_contacts
from kicad_tooling.hwrepo.pcb_gerber_x2_topology import evaluate_pcb_gerber_x2_topology
from kicad_tooling.hwrepo.pcb_gerber_x2_topology_models import PcbGerberX2TopologyResult
from tests.pcb_gerber_x2_support import release_inputs_from_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-topology"


def _evaluate_d356(path: Path) -> PcbGerberX2TopologyResult:
    """Evaluate one altered D356 file against the fixed synthetic copper export."""
    copper_files = (
        ("F.Cu", FIXTURE_ROOT / "synthetic-F_Cu.gbr"),
        ("B.Cu", FIXTURE_ROOT / "synthetic-B_Cu.gbr"),
    )
    inputs = release_inputs_from_fixture(
        FIXTURE_ROOT,
        copper_files,
        FIXTURE_ROOT / "synthetic-PTH.drl",
        ipc_d356_path=path,
    )
    return evaluate_pcb_gerber_x2_topology(inputs)


@pytest.mark.design_lint_rule(rule_id="pcb.export_contact_identity")
def test_d356_pad_coordinate_without_matching_copper_is_reported(tmp_path: Path) -> None:
    lines = (FIXTURE_ROOT / "board.d356").read_text(encoding="ascii").splitlines()
    altered: list[str] = []
    changed_contact = False
    for line in lines:
        if "J1    -1" in line:
            line = line.replace("X+003937Y-003937", "X+099999Y+099999", 1)
            changed_contact = True
        altered.append(line)
    assert changed_contact
    d356_path = tmp_path / "pad-without-copper.d356"
    d356_path.write_text("\n".join(altered) + "\n", encoding="ascii")

    result = _evaluate_d356(d356_path)

    missing = tuple(
        item
        for item in result.findings
        if item.code == "pcb.export_connectivity.contact_missing_copper"
    )
    assert len(missing) == 1
    assert missing[0].contacts == ("J1.1",)


@pytest.mark.design_lint_rule(rule_id="pcb.export_contact_identity")
def test_d356_pad_net_mismatch_with_exported_copper_is_reported(tmp_path: Path) -> None:
    lines = (FIXTURE_ROOT / "board.d356").read_text(encoding="ascii").splitlines()
    altered: list[str] = []
    changed_contact = False
    for line in lines:
        if "J1    -1" in line:
            line = line.replace("RETURN_A", "RETURN_B", 1)
            changed_contact = True
        altered.append(line)
    assert changed_contact
    d356_path = tmp_path / "pad-net-mismatch.d356"
    d356_path.write_text("\n".join(altered) + "\n", encoding="ascii")

    result = _evaluate_d356(d356_path)

    mismatches = tuple(
        item
        for item in result.findings
        if item.code == "pcb.export_connectivity.contact_net_mismatch"
    )
    assert len(mismatches) == 1
    assert mismatches[0].contacts == ("J1.1",)
    assert set(mismatches[0].nets) == {"RETURN_A", "RETURN_B"}


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
@pytest.mark.design_lint_rule(rule_id="pcb.export_contact_identity")
def test_ipc356_blind_via_records_are_parsed_as_native_via_contacts(tmp_path: Path) -> None:
    source = (FIXTURE_ROOT / "board.d356").read_text(encoding="ascii")
    records = source.splitlines()
    via_lines = tuple(
        index
        for index, line in enumerate(records)
        if line.startswith("317") and line[20:26].strip() == "VIA"
    )
    assert len(via_lines) == 2
    for index in via_lines:
        records[index] = f"307{records[index][3:]}"
    blind_via_path = tmp_path / "blind-vias.d356"
    blind_via_path.write_text("\n".join(records) + "\n", encoding="ascii")

    contacts = read_ipc356_contacts(blind_via_path).contacts

    vias = tuple(contact for contact in contacts if contact.is_via)
    assert len(vias) == 2
    assert all(contact.has_plated_barrel for contact in vias)
    assert {contact.net for contact in vias} == {"RETURN_A"}


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
def test_ipc356_blind_via_continuation_records_fail_closed(tmp_path: Path) -> None:
    source = (FIXTURE_ROOT / "board.d356").read_text(encoding="ascii")
    unsupported = tmp_path / "blind-via-continuation.d356"
    unsupported.write_text(source + "027 NOREF NPIN A01X+000000Y+000000\n", encoding="ascii")

    with pytest.raises(IncompleteGerberEvidence, match="continuation record.*unsupported"):
        read_ipc356_contacts(unsupported)


@pytest.mark.design_lint_rule(rule_id="pcb.export_pin_relationship")
def test_ipc356_explicit_n_c_pad_is_preserved_as_unconnected_evidence(tmp_path: Path) -> None:
    path = tmp_path / "unconnected-pad.d356"
    path.write_text(
        "P  UNITS CUST 0\n"
        "327N/C              J7    -1          A01X+001969Y-007874X0394Y0394R000S2\n"
        "999\n",
        encoding="ascii",
    )

    evidence = read_ipc356_contacts(path)

    assert evidence.contacts == ()
    assert evidence.unconnected_pads == ("J7.1",)


@pytest.mark.design_lint_rule(rule_id="pcb.export_pin_relationship")
def test_ipc356_rejects_duplicate_connected_and_n_c_pad_records(tmp_path: Path) -> None:
    path = tmp_path / "duplicate-pad.d356"
    path.write_text(
        "P  UNITS CUST 0\n"
        "327N/C              J7    -1          A01X+001969Y-007874X0394Y0394R000S2\n"
        "327RETURN_A         J7    -1    A01X+001969Y-007874X0394Y0394R000S2\n"
        "999\n",
        encoding="ascii",
    )

    with pytest.raises(IncompleteGerberEvidence, match="duplicate contact identity"):
        read_ipc356_contacts(path)
