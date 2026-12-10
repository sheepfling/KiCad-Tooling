"""Fault/control regressions for uncontacted source-attributed export copper."""

from __future__ import annotations

import re
from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_gerber_x2_release_inputs import PcbGerberX2ReleaseInputs
from kicad_tooling.hwrepo.pcb_gerber_x2_topology import evaluate_pcb_gerber_x2_topology
from kicad_tooling.hwrepo.pcb_gerber_x2_topology_models import PcbGerberX2TopologyResult
from tests.pcb_gerber_x2_support import release_inputs_from_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-topology"
RULE_ID = "pcb.export_uncontacted_copper"
FINDING_CODE = "pcb.export_connectivity.uncontacted_copper"
NO_D356_RULE_ID = "pcb.export_copper_no_d356_contact"
NO_D356_FINDING_CODE = "pcb.export_connectivity.no_d356_contact"


def _inputs(front: Path, ipc_d356: Path | None = None) -> PcbGerberX2ReleaseInputs:
    return release_inputs_from_fixture(
        FIXTURE_ROOT,
        (
            ("F.Cu", front),
            ("B.Cu", FIXTURE_ROOT / "synthetic-B_Cu.gbr"),
        ),
        FIXTURE_ROOT / "synthetic-PTH.drl",
        ipc_d356_path=ipc_d356,
    )


def _append_island(source: Path, destination: Path, net: str) -> Path:
    contents = source.read_text(encoding="ascii")
    end = "M02*"
    island = f"%TO.N,{net}*%\nD13*\nX40000000Y-30000000D02*\nX41000000Y-30000000D01*\n%TD*%\nM02*"
    assert contents.count(end) == 1
    destination.write_text(contents.replace(end, island, 1), encoding="ascii")
    return destination


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=NO_D356_RULE_ID)
def test_uncontacted_export_component_on_contacted_net_is_reviewed(tmp_path: Path) -> None:
    control = evaluate_pcb_gerber_x2_topology(_inputs(FIXTURE_ROOT / "synthetic-F_Cu.gbr"))
    assert not any(item.code == FINDING_CODE for item in control.findings)
    assert not any(item.code == NO_D356_FINDING_CODE for item in control.findings)

    fault_path = _append_island(
        FIXTURE_ROOT / "synthetic-F_Cu.gbr",
        tmp_path / "fault-uncontacted-return-copper.gbr",
        "RETURN_A",
    )
    inputs = _inputs(fault_path)
    first = evaluate_pcb_gerber_x2_topology(inputs)
    repeated = evaluate_pcb_gerber_x2_topology(inputs)
    findings = tuple(item for item in first.findings if item.code == FINDING_CODE)

    assert first == repeated
    assert len(findings) == 1
    finding = findings[0]
    assert finding.severity == "REVIEW"
    assert finding.nets == ("RETURN_A",)
    assert finding.layers == ("F.Cu",)
    assert "not reached by IPC-D-356 contacts" in finding.summary
    assert "F.Cu:object-" in finding.summary
    assert sha256(fault_path.read_bytes()).hexdigest() in finding.evidence_sha256


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=NO_D356_RULE_ID)
def test_no_d356_contact_gets_coverage_review_without_duplicate_island_finding(
    tmp_path: Path,
) -> None:
    fault_path = _append_island(
        FIXTURE_ROOT / "synthetic-F_Cu.gbr",
        tmp_path / "fault-unreferenced-net-copper.gbr",
        "UNREFERENCED",
    )

    result = evaluate_pcb_gerber_x2_topology(_inputs(fault_path))

    assert not any(item.code == FINDING_CODE for item in result.findings)
    findings = tuple(item for item in result.findings if item.code == NO_D356_FINDING_CODE)
    assert len(findings) == 1
    assert findings[0].severity == "REVIEW"
    assert findings[0].nets == ("UNREFERENCED",)
    assert findings[0].layers == ("F.Cu",)
    assert "no IPC-D-356 contact record" in findings[0].summary
    assert "F.Cu:object-" in findings[0].summary
    assert sha256(fault_path.read_bytes()).hexdigest() in findings[0].evidence_sha256


@pytest.mark.design_lint_rule(rule_id=NO_D356_RULE_ID)
def test_contact_net_mismatch_takes_precedence_over_no_d356_contact_review(
    tmp_path: Path,
) -> None:
    contents = (FIXTURE_ROOT / "synthetic-F_Cu.gbr").read_text(encoding="ascii")
    fault_path = tmp_path / "fault-contact-net-mismatch.gbr"
    fault_path.write_text(contents.replace("RETURN_A", "ORPHANED"), encoding="ascii")

    result = evaluate_pcb_gerber_x2_topology(_inputs(fault_path))

    assert any(
        item.code == "pcb.export_connectivity.contact_net_mismatch" for item in result.findings
    )
    assert not any(item.code == NO_D356_FINDING_CODE for item in result.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
def test_contact_identity_fault_does_not_duplicate_as_uncontacted_copper(
    tmp_path: Path,
) -> None:
    source = (FIXTURE_ROOT / "board.d356").read_text(encoding="ascii").splitlines()
    changed = [
        re.sub(
            r"X[+-]\d+Y[+-]\d+",
            f"X+099999Y+{100_000 + index:06d}",
            line,
            count=1,
        )
        if line.startswith("327RETURN_A")
        else line
        for index, line in enumerate(source)
    ]
    assert changed != source
    d356 = tmp_path / "fault-return-contact-coordinates.d356"
    d356.write_text("\n".join(changed) + "\n", encoding="ascii")

    result = evaluate_pcb_gerber_x2_topology(
        _inputs(FIXTURE_ROOT / "synthetic-F_Cu.gbr", ipc_d356=d356)
    )

    assert any(
        item.code == "pcb.export_connectivity.contact_missing_copper" for item in result.findings
    )
    assert not any(item.code == FINDING_CODE for item in result.findings)


@pytest.mark.design_lint_rule(rule_id=RULE_ID)
@pytest.mark.design_lint_rule(rule_id=NO_D356_RULE_ID)
def test_island_finding_is_invariant_to_inert_gerber_comments(tmp_path: Path) -> None:
    contacted_fault = _append_island(
        FIXTURE_ROOT / "synthetic-F_Cu.gbr",
        tmp_path / "fault-contacted-island.gbr",
        "RETURN_A",
    )
    fault_path = _append_island(
        contacted_fault,
        tmp_path / "fault-island.gbr",
        "UNREFERENCED",
    )
    commented_path = tmp_path / "fault-island-commented.gbr"
    contents = fault_path.read_text(encoding="ascii")
    marker = "%FSLAX46Y46*%\n"
    assert marker in contents
    commented_path.write_text(
        contents.replace(marker, marker + "G04 Synthetic inert note*\n", 1),
        encoding="ascii",
    )

    original = evaluate_pcb_gerber_x2_topology(_inputs(fault_path))
    commented = evaluate_pcb_gerber_x2_topology(_inputs(commented_path))

    def semantics(result: PcbGerberX2TopologyResult) -> tuple[tuple[object, ...], ...]:
        return tuple(
            (item.code, item.severity, item.nets, item.layers, item.contacts, item.summary)
            for item in result.findings
        )

    assert semantics(commented) == semantics(original)
