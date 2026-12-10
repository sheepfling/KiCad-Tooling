"""Synthetic fault/control tests for source-bound exported-copper topology."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from kicad_tooling.hwrepo.pcb_gerber_x2_errors import IncompleteGerberEvidence
from kicad_tooling.hwrepo.pcb_gerber_x2_excellon import read_full_stack_plated_drill
from kicad_tooling.hwrepo.pcb_gerber_x2_release_inputs import PcbGerberX2ReleaseInputs
from kicad_tooling.hwrepo.pcb_gerber_x2_topology import evaluate_pcb_gerber_x2_topology
from kicad_tooling.hwrepo.pcb_gerber_x2_topology_models import PcbGerberX2TopologyResult
from kicad_tooling.hwrepo.pcb_return_path_models import (
    PcbReturnDomainRequirement,
    PcbReturnEndpointRequirement,
)
from tests.pcb_gerber_x2_support import release_inputs_from_fixture

pytestmark = [pytest.mark.design_lint, pytest.mark.pcb_lint, pytest.mark.evidence_lint]

FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-topology"
FOUR_LAYER_FIXTURE_ROOT = Path(__file__).parent / "fixtures" / "pcb-gerber-topology-4layer"
BOARD_SHA256 = "0476efb5d4bdabd8bdd0ce0c32f22f25942d94138b7bf7c82ccb0bf4e97578bf"
FOUR_LAYER_BOARD_SHA256 = "af15659df1d4eafa1bc3a375bd7b9e85e471016227141449346d2c43a6c396c7"


def _inputs(
    *,
    front: Path | None = None,
    back: Path | None = None,
    plated: Path | None = None,
    return_domains: tuple[PcbReturnDomainRequirement, ...] = (),
    ipc_d356: Path | None = None,
) -> PcbGerberX2ReleaseInputs:
    front_path = front or FIXTURE_ROOT / "synthetic-F_Cu.gbr"
    back_path = back or FIXTURE_ROOT / "synthetic-B_Cu.gbr"
    return release_inputs_from_fixture(
        FIXTURE_ROOT,
        (("F.Cu", front_path), ("B.Cu", back_path)),
        plated or FIXTURE_ROOT / "synthetic-PTH.drl",
        return_domains,
        ipc_d356,
    )


def _direct_domain(*pads: tuple[str, str]) -> PcbReturnDomainRequirement:
    return PcbReturnDomainRequirement(
        id="reviewed-return",
        basis="Synthetic direct return requirement",
        topology="direct",
        endpoints=tuple(
            PcbReturnEndpointRequirement(
                pad=pad,
                net=net,
                footprint="Connector_Generic:Conn_01x02",
            )
            for pad, net in pads
        ),
    )


def _four_layer_inputs(*, inner: Path | None = None) -> PcbGerberX2ReleaseInputs:
    inner_path = inner or FOUR_LAYER_FIXTURE_ROOT / "synthetic-In1_Cu.gbr"
    copper_files = (
        ("F.Cu", FOUR_LAYER_FIXTURE_ROOT / "synthetic-F_Cu.gbr"),
        ("In1.Cu", inner_path),
        ("In2.Cu", FOUR_LAYER_FIXTURE_ROOT / "synthetic-In2_Cu.gbr"),
        ("B.Cu", FOUR_LAYER_FIXTURE_ROOT / "synthetic-B_Cu.gbr"),
    )
    return release_inputs_from_fixture(FOUR_LAYER_FIXTURE_ROOT, copper_files)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_short")
@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
@pytest.mark.design_lint_rule(rule_id="pcb.export_contact_identity")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
def test_synthetic_layer_join_control_is_quiet_and_repeatable() -> None:
    inputs = _inputs()

    first = evaluate_pcb_gerber_x2_topology(inputs)
    second = evaluate_pcb_gerber_x2_topology(inputs)

    assert first == second
    assert first.source_sha256s
    assert first.findings == ()
    assert first.source_commit == "a" * 40
    assert first.kicad_version == "10.0.5"
    assert first.gerbonara_version == "1.5.0"
    assert first.geometry_version == "2.1.2"
    assert first.image.endswith("fdcfa0e8d41f640d16edfb28e027fe8862ab31af9e45dcacbc662cec5c916e4c")
    assert {"1" * 64, "2" * 64, "3" * 64, "b" * 64, "d" * 64, "e" * 64, "f" * 64} <= set(
        first.source_sha256s
    )
    assert sha256((FIXTURE_ROOT / "synthetic-PTH.drl").read_bytes()).hexdigest() in set(
        first.source_sha256s
    )
    assert sha256((FIXTURE_ROOT / "board.d356").read_bytes()).hexdigest() in set(
        first.source_sha256s
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
def test_authored_direct_return_domain_passes_on_matching_export() -> None:
    inputs = _inputs(return_domains=(_direct_domain(("J1.1", "RETURN_A"), ("J2.1", "RETURN_A")),))

    result = evaluate_pcb_gerber_x2_topology(inputs)

    assert not any(
        item.code.startswith("pcb.export_connectivity.return_") for item in result.findings
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
def test_authored_common_return_catches_separately_named_exported_returns() -> None:
    inputs = _inputs(return_domains=(_direct_domain(("J1.1", "RETURN_A"), ("J3.1", "RETURN_A")),))

    result = evaluate_pcb_gerber_x2_topology(inputs)
    findings = {item.code: item for item in result.findings}

    assert "pcb.export_connectivity.return_endpoint_net_mismatch" in findings
    assert findings["pcb.export_connectivity.return_endpoint_net_mismatch"].contacts == ("J3.1",)
    assert "pcb.export_connectivity.return_domain_open" in findings
    assert findings["pcb.export_connectivity.return_domain_open"].severity == "REVIEW"


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
def test_authored_return_domain_reports_export_open_against_matching_net_names() -> None:
    inputs = _inputs(
        back=FIXTURE_ROOT / "fault-B_Cu-open.gbr",
        return_domains=(_direct_domain(("J1.1", "RETURN_A"), ("J2.1", "RETURN_A")),),
    )

    result = evaluate_pcb_gerber_x2_topology(inputs)

    assert any(
        item.code == "pcb.export_connectivity.return_domain_open" for item in result.findings
    )


@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
def test_authored_return_domain_reports_missing_exported_contact(tmp_path: Path) -> None:
    d356 = (FIXTURE_ROOT / "board.d356").read_text(encoding="ascii")
    altered = "\n".join(line for line in d356.splitlines() if "J3    -1" not in line) + "\n"
    d356_path = tmp_path / "missing-contact.d356"
    d356_path.write_text(altered, encoding="ascii")
    inputs = _inputs(
        ipc_d356=d356_path,
        return_domains=(_direct_domain(("J1.1", "RETURN_A"), ("J3.1", "RETURN_A")),),
    )

    result = evaluate_pcb_gerber_x2_topology(inputs)

    missing = tuple(
        item
        for item in result.findings
        if item.code == "pcb.export_connectivity.return_endpoint_missing"
    )
    assert len(missing) == 1
    assert missing[0].severity == "REVIEW"
    assert missing[0].contacts == ("J3.1",)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_short")
@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
@pytest.mark.design_lint_rule(rule_id="pcb.export_contact_identity")
@pytest.mark.design_lint_rule(rule_id="pcb.export_return_domain")
@pytest.mark.parametrize(
    ("rule_id", "fault_code"),
    (
        ("pcb.export_copper_open", "pcb.export_connectivity.open"),
        ("pcb.export_copper_short", "pcb.export_connectivity.short"),
        ("pcb.export_plated_span", "pcb.export_connectivity.via_drill_missing"),
        ("pcb.export_contact_identity", "pcb.export_connectivity.contact_missing_copper"),
        (
            "pcb.export_return_domain",
            "pcb.export_connectivity.return_endpoint_net_mismatch",
        ),
    ),
)
def test_export_findings_are_invariant_to_inert_gerber_comments(
    tmp_path: Path,
    rule_id: str,
    fault_code: str,
) -> None:
    """Inert Gerber comments change evidence hashes, not exported connectivity."""
    front = FIXTURE_ROOT / "synthetic-F_Cu.gbr"
    back = FIXTURE_ROOT / "synthetic-B_Cu.gbr"
    plated = FIXTURE_ROOT / "synthetic-PTH.drl"
    d356_path: Path | None = None
    return_domains: tuple[PcbReturnDomainRequirement, ...] = ()
    if rule_id == "pcb.export_copper_open":
        back = FIXTURE_ROOT / "fault-B_Cu-open.gbr"
    elif rule_id == "pcb.export_copper_short":
        front = FIXTURE_ROOT / "fault-F_Cu-cross-net-bridge.gbr"
    elif rule_id == "pcb.export_plated_span":
        plated = FIXTURE_ROOT / "fault-PTH-missing-via.drl"
    elif rule_id == "pcb.export_contact_identity":
        lines = (FIXTURE_ROOT / "board.d356").read_text(encoding="ascii").splitlines()
        altered = [
            line.replace("X+003937Y-003937", "X+099999Y+099999", 1) if "J1    -1" in line else line
            for line in lines
        ]
        assert altered != lines
        d356_path = tmp_path / "fault-contact-identity.d356"
        d356_path.write_text("\n".join(altered) + "\n", encoding="ascii")
    else:
        return_domains = (_direct_domain(("J1.1", "RETURN_A"), ("J3.1", "RETURN_A")),)

    baseline = evaluate_pcb_gerber_x2_topology(
        _inputs(
            front=front,
            back=back,
            plated=plated,
            ipc_d356=d356_path,
            return_domains=return_domains,
        )
    )
    assert any(item.code == fault_code for item in baseline.findings)

    def with_inert_comment(source: Path, name: str) -> Path:
        copy = tmp_path / name
        content = source.read_text(encoding="ascii")
        marker = "%FSLAX46Y46*%\n"
        assert marker in content
        copy.write_text(
            content.replace(marker, marker + "G04 Synthetic inert comment*\n", 1),
            encoding="ascii",
        )
        return copy

    changed = evaluate_pcb_gerber_x2_topology(
        _inputs(
            front=with_inert_comment(front, f"{rule_id.replace('.', '-')}-F_Cu.gbr"),
            back=with_inert_comment(back, f"{rule_id.replace('.', '-')}-B_Cu.gbr"),
            plated=plated,
            ipc_d356=d356_path,
            return_domains=return_domains,
        )
    )

    def semantics(result: PcbGerberX2TopologyResult) -> tuple[tuple[object, ...], ...]:
        return tuple(
            sorted(
                (
                    item.code,
                    item.severity,
                    item.nets,
                    item.layers,
                    item.contacts,
                    item.summary,
                )
                for item in result.findings
            )
        )

    assert semantics(changed) == semantics(baseline)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
def test_removed_back_layer_return_is_reported_as_review() -> None:
    result = evaluate_pcb_gerber_x2_topology(_inputs(back=FIXTURE_ROOT / "fault-B_Cu-open.gbr"))

    opens = tuple(item for item in result.findings if item.code == "pcb.export_connectivity.open")
    assert len(opens) == 1
    assert opens[0].severity == "REVIEW"
    assert opens[0].nets == ("RETURN_A",)
    assert {"F.Cu", "B.Cu"} == set(opens[0].layers)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_short")
def test_cross_net_gerber_bridge_is_reported_as_review() -> None:
    result = evaluate_pcb_gerber_x2_topology(
        _inputs(front=FIXTURE_ROOT / "fault-F_Cu-cross-net-bridge.gbr")
    )

    shorts = tuple(item for item in result.findings if item.code == "pcb.export_connectivity.short")
    assert shorts
    assert all(item.severity == "REVIEW" for item in shorts)
    assert all({"RETURN_A", "RETURN_B"} == set(item.nets) for item in shorts)
    assert all(item.layers == ("F.Cu",) for item in shorts)


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
def test_removed_plated_via_hit_is_reported_with_open_return() -> None:
    result = evaluate_pcb_gerber_x2_topology(
        _inputs(plated=FIXTURE_ROOT / "fault-PTH-missing-via.drl")
    )

    codes = {item.code for item in result.findings}
    assert "pcb.export_connectivity.via_drill_missing" in codes
    assert "pcb.export_connectivity.open" in codes
    missing = next(
        item for item in result.findings if item.code == "pcb.export_connectivity.via_drill_missing"
    )
    assert missing.contacts == ("via@11.999,-10.000mm",)


@pytest.mark.design_lint_rule(rule_id="pcb.export_plated_span")
def test_removed_through_hole_connector_barrel_is_reported_with_open_return() -> None:
    result = evaluate_pcb_gerber_x2_topology(
        _inputs(plated=FIXTURE_ROOT / "fault-PTH-missing-connector-pad.drl")
    )

    missing = tuple(
        item for item in result.findings if item.code == "pcb.export_connectivity.via_drill_missing"
    )
    opens = tuple(item for item in result.findings if item.code == "pcb.export_connectivity.open")
    assert len(missing) == 1
    assert missing[0].contacts == ("J5.1",)
    assert len(opens) == 1
    assert opens[0].nets == ("RETURN_B",)
    assert {"F.Cu", "B.Cu"} == set(opens[0].layers)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
def test_one_gerber_coordinate_step_gap_is_not_joined_by_round_buffer(
    tmp_path: Path,
) -> None:
    source = FIXTURE_ROOT / "synthetic-F_Cu.gbr"
    copied = tmp_path / "fault-one-coordinate-step-track-to-via-gap.gbr"
    contents = source.read_text(encoding="ascii")
    original = "X10000000Y-10000000D02*\nX12000000Y-10000000D01*"
    fault = "X10000000Y-10000000D02*\nX11599999Y-10000000D01*"
    assert contents.count(original) == 1
    copied.write_text(contents.replace(original, fault, 1), encoding="ascii")

    result = evaluate_pcb_gerber_x2_topology(_inputs(front=copied))

    opens = tuple(item for item in result.findings if item.code == "pcb.export_connectivity.open")
    assert len(opens) == 1
    assert opens[0].nets == ("RETURN_A",)


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_short")
def test_outer_only_cross_net_overlap_is_a_possible_short_review(tmp_path: Path) -> None:
    source = FIXTURE_ROOT / "synthetic-F_Cu.gbr"
    copied = tmp_path / "fault-outer-only-cross-net-overlap.gbr"
    contents = source.read_text(encoding="ascii")
    original_end = "M02*"
    copied_bridge = "D12*\n%TO.N,RETURN_B*%\nX12600001Y-10000000D03*\n%TD*%\nM02*"
    assert contents.count(original_end) == 1
    copied.write_text(contents.replace(original_end, copied_bridge, 1), encoding="ascii")

    result = evaluate_pcb_gerber_x2_topology(_inputs(front=copied))

    possible_shorts = tuple(
        item for item in result.findings if item.code == "pcb.export_connectivity.possible_short"
    )
    assert len(possible_shorts) == 1
    assert possible_shorts[0].severity == "REVIEW"
    assert set(possible_shorts[0].nets) == {"RETURN_A", "RETURN_B"}


@pytest.mark.design_lint_rule(rule_id="pcb.export_copper_open")
def test_four_layer_inner_route_is_connected_and_its_removal_is_reported() -> None:
    control_inputs = _four_layer_inputs()
    control = evaluate_pcb_gerber_x2_topology(control_inputs)

    assert sha256((FOUR_LAYER_FIXTURE_ROOT / "synthetic.kicad_pcb").read_bytes()).hexdigest() == (
        FOUR_LAYER_BOARD_SHA256
    )
    assert tuple(layer.layer for layer in control_inputs.copper_layers) == (
        "F.Cu",
        "In1.Cu",
        "In2.Cu",
        "B.Cu",
    )
    assert control.findings == ()

    fault = evaluate_pcb_gerber_x2_topology(
        _four_layer_inputs(inner=FOUR_LAYER_FIXTURE_ROOT / "fault-In1_Cu-open.gbr")
    )
    opens = tuple(item for item in fault.findings if item.code == "pcb.export_connectivity.open")
    assert len(opens) == 1
    assert opens[0].nets == ("RETURN_A",)
    assert {"F.Cu", "In1.Cu", "In2.Cu", "B.Cu"} <= set(opens[0].layers)


def test_changed_artifact_after_binding_fails_closed(tmp_path: Path) -> None:
    changed = tmp_path / "changed.gbr"
    original = (FIXTURE_ROOT / "synthetic-B_Cu.gbr").read_bytes()
    changed.write_bytes(original)
    inputs = _inputs(back=changed)
    changed.write_bytes(original + b"\n")

    with pytest.raises(ValueError, match="differs from its release binding"):
        evaluate_pcb_gerber_x2_topology(inputs)


def test_fixture_board_hash_is_stable_and_contains_synthetic_references() -> None:
    board = FIXTURE_ROOT / "synthetic.kicad_pcb"
    source = board.read_text(encoding="utf-8")

    assert sha256(board.read_bytes()).hexdigest() == BOARD_SHA256
    assert "Synthetic return contact" in source
    assert all(f'"{reference}"' in source for reference in ("J1", "J2", "J3", "J4", "J5", "J6"))


def test_non_full_stack_excellon_span_fails_closed(tmp_path: Path) -> None:
    source = (FIXTURE_ROOT / "synthetic-PTH.drl").read_text(encoding="ascii")
    malformed = tmp_path / "partial-PTH.drl"
    malformed.write_text(
        source.replace("TF.FileFunction,Plated,1,2,PTH", "TF.FileFunction,Plated,1,1,PTH"),
        encoding="ascii",
    )

    with pytest.raises(IncompleteGerberEvidence, match="full-stack PTH FileFunction"):
        read_full_stack_plated_drill(malformed, 2)
